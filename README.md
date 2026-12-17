# Forest Fire Detection

ForestWatch adalah aplikasi web lokal untuk mendeteksi indikasi api (`fire`) dan asap (`smoke`) dari kamera atau gambar JPG/PNG. Model deteksi objek sementara ini adalah YOLO26 Nano v3 dilatih melalui Roboflow dan menghasilkan kelas, skor keyakinan, serta koordinat kotak objek. Backend menjalankan inferensi di CPU menggunakan Roboflow Inference Models dan ONNX Runtime. Pemrosesan frame berlangsung di komputer pengguna.

## Arsitektur

```text
Browser (Vue 3 + Vite)  --JPEG frame-->  FastAPI lokal  -->  inference-models + ONNX CPU
        ^                                     |
        +-------- bbox, confidence -----------+
```

Model dimuat satu kali saat backend startup. Kamera diakses oleh browser (`getUserMedia`) setelah pengguna menekan **Mulai Kamera**. Menu **Uji Gambar** menerima JPG/PNG untuk dianalisis tanpa mencatat kejadian atau menyimpan bukti. Antarmuka memakai Plus Jakarta Sans dan ikon Lucide lokal. [Asal ilustrasi dashboard](frontend/ASSETS.md).

## Setup

Siapkan Python 3.11, Node.js 22.12 atau lebih baru, npm, dan akses Roboflow ke model yang dikonfigurasi. Model bawaan memerlukan API key yang berhak mengakses proyek Roboflow tersebut. Pengguna juga dapat mengatur ID model lain yang kompatibel dengan urutan kelas `fire`, `smoke`.

```powershell
# dari root project
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
```

Isi `ROBOFLOW_API_KEY` di file lokal `.env`:

```env
ROBOFLOW_API_KEY=...
ROBOFLOW_MODEL_ID=adika-arif-hidayat/forest-fire-detection-j2lvr-3-yolo26n-t1
```

Contoh lengkap tanpa secret: `.env.example`.

Frontend:

```powershell
cd frontend
npm ci
cd ..
```

## Menjalankan

Terminal 1 (dari root project):

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Terminal 2:

```powershell
cd frontend
npm run dev
```

- Frontend: http://localhost:5173
- API docs: http://127.0.0.1:8000/docs

## Endpoint

| Method | Path | Keterangan |
|---|---|---|
| GET | `/api/v1/health` | Status backend + model (200 hanya jika model siap, 503 jika belum) |
| GET | `/api/v1/model` | Info model, kelas, runtime, load time |
| POST | `/api/v1/detections/frame` | Multipart `file` JPEG/PNG, opsional `confidence_threshold`, `source` (`webcam`/`image_test`) dan `record` (default true) |
| GET | `/api/v1/metrics` | Metrik `current` jika ID model cocok, arsip `official` dan `independent` |
| GET | `/api/v1/events/summary` | Jumlah untuk seluruh riwayat, 5 kejadian terbaru, data grafik dari 50 kejadian terbaru |
| GET | `/api/v1/events` | Filter `limit`, `offset`, `class_name`, `review_status`, `from`, `to` (waktu ISO UTC inklusif) |
| PATCH | `/api/v1/events/{id}` | Ubah review status + optional `review_note` |
| GET | `/api/v1/events/{id}/snapshot/{original\|annotated}` | Evidence JPEG lokal |
| DELETE | `/api/v1/events/{id}/snapshot` | Hapus evidence manual, metadata event tetap ada |
| GET | `/api/v1/events/export?ids=1,2` | ZIP original, annotated, CSV, JSON event terpilih |
| GET | `/api/v1/settings` | Detection + snapshot storage setting dan usage |
| PUT | `/api/v1/settings` | Validasi + simpan setting ke SQLite |

## Halaman

| Route | Isi |
|---|---|
| `/` | Ringkasan semua kejadian, grafik keyakinan hingga 12 kejadian per kategori, tinjauan dan performa model |
| `/live` | Kamera, kotak prediksi, waktu inferensi, FPS, jumlah prediksi selama sesi |
| `/live?mode=gambar` | Analisis satu gambar lokal tanpa menyimpan hasil |
| `/evaluasi` | Perbandingan sebelum dan sesudah penyaringan duplikat, hasil per kelas dan arsip v2 |
| `/riwayat` | Filter jenis, status dan tanggal lokal, detail, tinjauan serta ekspor ZIP |
| `/pengaturan` | Ambang, interval, batas sisi terpanjang frame kamera, bukti dan diagnostik |

## Event aggregation dan evidence

Deteksi dengan kelas dan sumber yang sama dalam jendela 10 detik (`EVENT_WINDOW_SECONDS`) digabung menjadi satu kejadian. Satu frame menambah satu observasi per kelas meski berisi beberapa kotak. Riwayat sebelum perubahan bisa menghitung beberapa kotak sekelas sebagai observasi terpisah. Database dibuat otomatis di `storage/forest_fire.db`.

Untuk setiap event baru, backend menahan kandidat dari frame yang benar-benar diproses YOLO. Kandidat dengan confidence kelas event tertinggi disimpan **sekali** setelah event berakhir: `original.jpg` tanpa kotak dan `annotated.jpg` dengan seluruh bounding box frame tersebut. Lokasi: `storage/detection_snapshots/YYYY/MM/DD/event_id/`. SQLite menyimpan relative path, timestamp, object count snapshot, dan metadata bounding box; bukan binary gambar.

`detection_count` adalah **Observation Count** (jumlah respons deteksi selama event), bukan jumlah objek fisik. `snapshot_object_count` adalah jumlah bounding box pada satu snapshot representatif. Bukti lama yang dibuat sebelum fitur ini tampil sebagai `Evidence unavailable`. Pengguna dapat review, memberi catatan, export ZIP (hanya event yang sudah ditinjau dan punya evidence), atau menghapus evidence manual. Evidence tidak diunggah, tidak menjadi training label, dan tidak pernah dihapus otomatis.

## Testing

```powershell
# unit + integration test (model di-mock, tanpa webcam)
.\.venv\Scripts\python.exe -m pytest -q

# cek grafik evaluasi pada backend aktif
.\.venv\Scripts\python.exe backend\tests\manual_metrics_check.py

cd frontend
npm test
npm run build
cd ..
```

Skrip lama `backend/tests/manual_api_check.py` mengubah riwayat dan pengaturan server aktif. Gunakan hanya dengan database uji. Untuk skrip pengujian gambar manual, sediakan gambar sendiri pada `test_images/smokefire_test_1138.jpg`.

```powershell
.\.venv\Scripts\python.exe test_model.py     # inference gambar -> result.jpg
.\.venv\Scripts\python.exe test_webcam.py    # webcam lokal + OpenCV window
```

Keduanya membaca `ROBOFLOW_*` dari environment shell, bukan dari `.env` otomatis.

## Metrik evaluasi

Model v3 memakai penyaringan kotak tumpang tindih per kelas (NMS, IoU 0,50). Ambang 25% dipilih dari 314 gambar validasi. Pada 157 gambar uji dataset v2, F1 makro naik dari 72,67% menjadi 77,09%. Prediksi salah turun dari 105 ke 66, sementara objek terlewat naik dari 85 ke 87. Ini hasil per kotak. Tumpang tindih dengan data latih v3 belum dapat dipastikan. [Metode dan cara mengulang evaluasi](evaluation/README.md).

## Keterbatasan

- Prototipe akademik; hasil deteksi butuh verifikasi manusia dan bukan konfirmasi kebakaran.
- Tidak adanya deteksi tidak berarti area aman.
- Model pernah salah mengklasifikasikan senter sebagai `fire`.
- CPU laptop; target 1–2 inference/detik, bukan 30 FPS.
- Review false positive hanya catatan audit, tidak otomatis menjadi label training.
- Ekspor CSV tersedia dalam ZIP untuk bukti yang sudah ditinjau.
