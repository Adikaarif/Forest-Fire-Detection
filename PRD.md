# PRODUCT REQUIREMENTS DOCUMENT (PRD)

# Forest Fire Detection Monitoring Dashboard

**Versi dokumen:** 1.0  
**Status:** Ready for implementation  
**Jenis proyek:** Prototipe akademik — supervised object detection  
**Bahasa aplikasi:** Bahasa Indonesia  
**Target deployment:** Localhost / laptop Windows  
**Pemilik proyek:** Adika  

---

## 1. Ringkasan Produk

Forest Fire Detection Monitoring Dashboard adalah aplikasi web lokal untuk mendemonstrasikan deteksi objek api (`fire`) dan asap (`smoke`) pada gambar/video webcam menggunakan model YOLO26 Nano yang telah dilatih melalui Roboflow Custom Training.

Aplikasi menggunakan arsitektur **local inference**. Model dijalankan di laptop menggunakan Roboflow Inference Models dengan backend ONNX CPU. Frontend mengambil gambar dari webcam browser, mengirim frame ke backend FastAPI lokal, lalu menampilkan hasil deteksi berupa bounding box, nama kelas, dan confidence score.

Aplikasi juga menyediakan halaman evaluasi model dan riwayat event deteksi. Nilai evaluasi harus berasal dari hasil evaluasi dataset yang nyata, bukan angka contoh atau nilai yang dibuat oleh frontend.

### 1.1 Kondisi proyek saat PRD dibuat

Hal-hal berikut sudah berhasil dilakukan dan harus dipertahankan:

- Dataset dan anotasi bounding box telah dibuat/diatur di Roboflow.
- Class model: `fire` dan `smoke`.
- Model YOLO26 Nano telah selesai dilatih di Roboflow.
- Dataset dapat diunduh ke laptop.
- Python virtual environment `.venv` telah dibuat dan digunakan.
- Model dapat dimuat dari Roboflow menggunakan `inference_models.AutoModel`.
- Runtime lokal yang sudah terbukti bekerja adalah ONNX CPU dengan `CPUExecutionProvider`.
- `test_model.py` berhasil melakukan inference pada gambar lokal dan menyimpan `result.jpg`.
- `test_webcam.py` berhasil membuka webcam dan menjalankan inference lokal.
- Waktu pemuatan model yang pernah teramati sekitar 5,93 detik pada satu sesi. Waktu inference satu gambar 1920x1080 yang pernah teramati sekitar 0,202 detik. Angka ini hanya hasil pengujian awal, bukan jaminan performa aplikasi.
- Konfigurasi `ROBOFLOW_API_KEY` dan `ROBOFLOW_MODEL_ID` disimpan di file `.env` dan dibaca menggunakan `python-dotenv`.

### 1.2 Keputusan teknologi

| Bagian | Teknologi | Catatan |
|---|---|---|
| Model | YOLO26 Nano hasil Roboflow | Training tidak dilakukan ulang oleh aplikasi |
| Model runtime | `inference-models` / Roboflow Inference Models | Gunakan alur `AutoModel.from_pretrained` yang sudah diuji |
| Runtime CPU | ONNX Runtime CPU | `CPUExecutionProvider`, tidak mengasumsikan CUDA/NVIDIA |
| Backend | Python + FastAPI | Berjalan di localhost |
| Image processing | OpenCV | Decode frame JPEG di backend |
| Detection structure | Supervision | Konversi hasil melalui `to_supervision()` sebagaimana skrip yang sudah berhasil |
| Frontend | Vue 3 + Vite | Gunakan Composition API dan `<script setup>` |
| Frontend language | TypeScript direkomendasikan | Ikuti bahasa project yang sudah ada bila frontend sudah dibuat |
| UI styling | Bootstrap 5 + CSS scoped/custom | Gunakan Bootstrap bila sudah terpasang; hindari perubahan CSS global yang tidak perlu |
| Chart | Chart.js atau komponen chart yang sudah tersedia | Hanya untuk metrik evaluasi nyata |
| Database | SQLite | Menyimpan event deteksi dan pengaturan lokal |
| Config | `.env` + `python-dotenv` | Rahasia hanya di backend |

**Penting:** jangan mengganti runtime yang sudah berhasil dengan Ultralytics tanpa alasan teknis yang terbukti. Untuk aplikasi ini, gunakan `inference-models` yang sudah berhasil menjalankan model lokal. Ultralytics dan notebook tidak dibutuhkan untuk inference saat ini. Notebook hanya diperlukan bila proyek melakukan eksperimen/training ulang.

---

## 2. Tujuan Produk

### 2.1 Tujuan utama

1. Menjalankan model YOLO26 Nano hasil training Roboflow secara lokal di CPU laptop.
2. Menyediakan dashboard web untuk memulai dan menghentikan webcam laptop.
3. Mendeteksi objek `fire` dan `smoke` dari frame webcam.
4. Menampilkan bounding box, class name, dan confidence score di atas preview kamera.
5. Menyimpan ringkasan event deteksi secara lokal agar dapat ditinjau kembali.
6. Menampilkan metrik evaluasi model dari sumber hasil evaluasi yang sebenarnya.
7. Membuat aplikasi yang mudah didemonstrasikan dan dijelaskan dalam presentasi akademik.

### 2.2 Bukan tujuan produk

- Bukan sistem peringatan dini kebakaran hutan yang siap digunakan untuk keselamatan publik.
- Tidak menjamin semua kebakaran akan terdeteksi.
- Tidak menyatakan suatu area aman hanya karena model tidak menemukan objek.
- Tidak mengirim frame webcam ke Roboflow Hosted API.
- Tidak melakukan training ulang ketika aplikasi web dijalankan.
- Tidak mengubah dataset atau anotasi secara otomatis.
- Tidak menggunakan GPS, peta, satelit, notifikasi SMS, WhatsApp, email, atau integrasi layanan eksternal pada MVP.
- Tidak melakukan streaming 30 FPS. Prioritasnya adalah demo local inference yang stabil di laptop dengan RAM 8 GB dan AMD Ryzen 3 integrated graphics.

---

## 3. Target Pengguna dan Skenario Utama

### 3.1 Target pengguna

- Pemilik/presenter proyek yang menjalankan dashboard di laptop Windows.
- Dosen atau penguji yang melihat proses deteksi dan hasil evaluasi.

### 3.2 Skenario utama

1. Pengguna membuka dashboard lokal.
2. Backend memuat model lokal saat startup.
3. Dashboard memeriksa status backend dan model.
4. Pengguna membuka halaman Live Detection.
5. Pengguna memilih kamera laptop dan memberikan izin browser.
6. Pengguna menekan tombol **Mulai Deteksi**.
7. Browser menampilkan video dan mengambil frame secara berkala.
8. Frame dikirim ke FastAPI lokal.
9. FastAPI menjalankan model di CPU dan mengembalikan hasil prediksi.
10. Frontend menggambar bounding box dan informasi deteksi.
11. Backend menggabungkan prediksi berulang menjadi event agar database tidak menyimpan satu record untuk setiap frame.
12. Pengguna dapat membuka halaman Riwayat Deteksi dan Evaluasi Model.
13. Pengguna menghentikan kamera. Semua media track harus dilepas.

---

## 4. Arsitektur Sistem

```text
┌─────────────────────────────────────────────┐
│                 Browser                     │
│            Vue 3 + Vite                      │
│                                             │
│  Dashboard / Live Detection / Evaluation    │
│  getUserMedia() / Video / Canvas Overlay     │
└──────────────────────┬──────────────────────┘
                       │ HTTP localhost
                       │ JPEG frame + request
                       ▼
┌─────────────────────────────────────────────┐
│              FastAPI Backend                │
│                                             │
│  Health / Model Info / Detect Frame          │
│  Metrics / Detection Events / Settings       │
│                                             │
│  Model service singleton                    │
│  Frame decode + confidence filtering         │
│  Event aggregation + persistence             │
└───────────────┬──────────────────┬───────────┘
                │                  │
                ▼                  ▼
┌────────────────────────┐  ┌──────────────────┐
│ Roboflow Inference     │  │ SQLite           │
│ Models + ONNX CPU      │  │ Local event log  │
│ YOLO26 Nano            │  │ Settings         │
└────────────────────────┘  └──────────────────┘
```

### 4.1 Prinsip arsitektur

- Browser hanya bertanggung jawab atas akses webcam, preview video, pengambilan frame, dan visualisasi hasil.
- Backend bertanggung jawab atas pemuatan model, inference, filtering, event aggregation, konfigurasi, dan database.
- Model dimuat **satu kali saat backend startup**, bukan setiap request.
- Semua inference dilakukan di laptop menggunakan CPU.
- Browser tidak boleh memiliki Roboflow Private API Key.
- Frame tidak boleh dikirim ke Roboflow Hosted API.
- Backend berjalan pada `127.0.0.1` secara default.
- Jangan membuat implementasi webcam kedua di backend untuk alur web. Untuk aplikasi web, kamera diakses oleh browser dengan `navigator.mediaDevices.getUserMedia()`.
- Skrip `test_model.py` dan `test_webcam.py` tetap dipertahankan sebagai pembanding/regression test manual.

### 4.2 Alur model lokal

1. Backend membaca `.env` dari root project.
2. Backend memvalidasi `ROBOFLOW_MODEL_ID` dan `ROBOFLOW_API_KEY`.
3. Backend memanggil `AutoModel.from_pretrained()` dengan backend ONNX dan `CPUExecutionProvider`.
4. Library dapat membutuhkan koneksi internet saat autentikasi/pengambilan paket model pertama kali atau ketika cache belum tersedia.
5. Setelah model tersedia dalam cache lokal, frame inference diproses di CPU laptop. Jangan mengirim frame ke layanan hosted.
6. Backend mempertahankan object model yang sama selama proses hidup.

---

## 5. Struktur Direktori Target

Jangan menghapus file yang sudah ada. Agent harus memeriksa struktur project terlebih dahulu dan menyesuaikan implementasi secara bertahap.

Struktur target yang disarankan:

```text
Forest Fire Detection/
│
├── .venv/                         # Python virtual environment yang sudah ada
├── .env                           # Secret lokal; tidak boleh di-commit
├── .env.example                   # Contoh konfigurasi tanpa secret
├── .gitignore
├── PRD.md
│
├── dataset/                       # Dataset hasil export Roboflow
│   ├── train/
│   ├── valid/
│   ├── test/
│   └── data.yaml
│
├── test_images/                   # Gambar pengujian lokal
├── test_model.py                  # Skrip yang sudah berhasil; pertahankan
├── test_webcam.py                 # Skrip yang sudah berhasil; pertahankan
├── result.jpg                     # Output uji gambar; boleh di-ignore Git
│
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                # FastAPI application + lifespan
│   │   ├── core/
│   │   │   ├── config.py          # Baca konfigurasi environment
│   │   │   └── logging_config.py
│   │   ├── api/
│   │   │   └── routes/
│   │   │       ├── health.py
│   │   │       ├── model.py
│   │   │       ├── detections.py
│   │   │       ├── metrics.py
│   │   │       └── settings.py
│   │   ├── schemas/
│   │   │   ├── detection.py
│   │   │   ├── model.py
│   │   │   ├── metrics.py
│   │   │   └── settings.py
│   │   ├── services/
│   │   │   ├── model_service.py
│   │   │   ├── inference_service.py
│   │   │   ├── event_service.py
│   │   │   └── metrics_service.py
│   │   └── database/
│   │       ├── connection.py
│   │       ├── models.py
│   │       └── repository.py
│   └── tests/
│       ├── test_health.py
│       ├── test_detections.py
│       └── test_metrics.py
│
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── .env.example
│   └── src/
│       ├── main.ts
│       ├── App.vue
│       ├── router/
│       ├── layouts/
│       ├── views/
│       │   ├── DashboardView.vue
│       │   ├── LiveDetectionView.vue
│       │   ├── ModelEvaluationView.vue
│       │   ├── DetectionHistoryView.vue
│       │   └── SettingsView.vue
│       ├── components/
│       │   ├── AppSidebar.vue
│       │   ├── AppHeader.vue
│       │   ├── StatCard.vue
│       │   ├── CameraPreview.vue
│       │   ├── DetectionOverlay.vue
│       │   ├── DetectionBadge.vue
│       │   ├── ModelStatusCard.vue
│       │   ├── EmptyState.vue
│       │   └── ErrorState.vue
│       ├── services/
│       │   ├── api.ts
│       │   ├── camera.service.ts
│       │   └── detection.service.ts
│       ├── composables/
│       │   ├── useCamera.ts
│       │   ├── useLiveDetection.ts
│       │   └── useDashboard.ts
│       ├── types/
│       │   ├── detection.ts
│       │   ├── metrics.ts
│       │   └── settings.ts
│       └── assets/
│
├── evaluation/
│   ├── model_metrics.json          # Nilai dari evaluasi Roboflow/test set; jangan diisi data palsu
│   └── README.md                   # Sumber dan cara memperbarui metrik
│
├── storage/
│   └── forest_fire.db              # SQLite; dibuat otomatis
│
└── logs/                           # Log lokal; jangan menyimpan API Key
```

Agent boleh sedikit menyesuaikan struktur berdasarkan project yang sudah ada, tetapi harus mempertahankan pemisahan `frontend`, `backend`, `dataset`, `evaluation`, dan konfigurasi rahasia.

---

## 6. Functional Requirements

Prioritas: **P0 = wajib MVP**, **P1 = penting setelah MVP stabil**, **P2 = tambahan**.

### FR-01 — Backend startup dan model loading [P0]

- FastAPI harus memuat konfigurasi `.env` menggunakan `python-dotenv` atau mekanisme konfigurasi yang kompatibel.
- Environment wajib:
  - `ROBOFLOW_API_KEY`
  - `ROBOFLOW_MODEL_ID`
- Environment opsional:
  - `APP_HOST=127.0.0.1`
  - `APP_PORT=8000`
  - `MODEL_CONFIDENCE=0.25`
  - `CAMERA_FRAME_INTERVAL_MS=500`
  - `MAX_FRAME_WIDTH=640`
  - `MAX_UPLOAD_SIZE_MB=5`
  - `DATABASE_PATH=storage/forest_fire.db`
  - `CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`
- Model dimuat dengan implementasi yang sama dengan skrip yang telah berhasil:

```python
model = AutoModel.from_pretrained(
    MODEL_ID,
    api_key=API_KEY,
    backend="onnx",
    onnx_execution_providers=["CPUExecutionProvider"]
)
```

- Panggil konfigurasi tersebut satu kali dalam FastAPI lifespan/startup.
- Simpan model dalam satu service/singleton yang dapat digunakan endpoint inference.
- Jangan memuat ulang model setiap request.
- Jika model gagal dimuat, backend harus tetap memberikan error status yang informatif dan tidak berpura-pura sehat. Endpoint inference mengembalikan HTTP 503.
- Health endpoint membedakan backend hidup dengan model siap.
- Jangan mencetak API Key ke log.

### FR-02 — Local webcam dari browser [P0]

- Frontend menggunakan `navigator.mediaDevices.getUserMedia()`.
- User dapat memilih kamera jika terdapat beberapa kamera.
- User dapat menekan **Mulai Kamera** dan **Hentikan Kamera**.
- Minta izin kamera hanya setelah tindakan user.
- Tampilkan pesan jika permission ditolak atau kamera tidak tersedia.
- Ketika stop, pindahkan semua `MediaStreamTrack` ke status `ended` melalui `track.stop()` dan kosongkan `video.srcObject`.
- Ketika pindah halaman/unmount, kamera harus dihentikan.
- Aplikasi dijalankan pada `localhost`, yang merupakan secure context untuk akses webcam browser.
- Preview video harus tetap terlihat meskipun inference sedang berjalan.

### FR-03 — Frame capture dan pengiriman inference [P0]

- Frontend mengambil frame dari elemen video melalui canvas.
- Default target inference: sekitar 2 frame per detik (`500 ms` interval), dapat diubah pada Settings.
- Default ukuran frame inference maksimal 640 piksel pada sisi terpanjang, aspect ratio harus dipertahankan.
- Encode gambar menjadi JPEG, quality awal sekitar 0.75.
- Jangan mengirim request baru jika request sebelumnya belum selesai. Frame yang terlewat boleh di-drop; jangan menumpuk antrean frame.
- Hentikan timer/request baru ketika user menghentikan kamera.
- Tampilkan status `Memproses` saat request berlangsung.
- Timeout request harus ditangani dengan pesan yang dapat dipahami.
- Jika request gagal, preview kamera tetap berjalan dan UI memberikan opsi mencoba kembali.

### FR-04 — Object detection [P0]

- Backend menerima gambar JPEG/PNG melalui multipart upload.
- Backend memvalidasi tipe file, ukuran file, dan keberhasilan decode OpenCV.
- Backend menjalankan model lokal pada CPU.
- Ikuti pola inference yang telah berhasil di test script, yaitu pemanggilan model terhadap image array dan konversi hasil `predictions[0].to_supervision()`.
- Gunakan class mapping yang diverifikasi dari model/dataset:
  - `0` → `fire`
  - `1` → `smoke`
- Jangan mengasumsikan mapping diam-diam jika metadata model menunjukkan urutan berbeda. Bila terjadi ketidaksesuaian, tampilkan error konfigurasi dan minta pemetaan diperbaiki.
- Filter hasil berdasarkan confidence threshold aktif. Filtering boleh dilakukan di backend setelah konversi ke object detections agar tidak bergantung pada parameter inference yang belum diverifikasi.
- Kembalikan setiap detection berisi class ID, class name, confidence, dan bounding box.
- Bounding box dalam response API menggunakan koordinat normalized 0–1 relatif terhadap frame asli agar mudah digambar pada ukuran preview berbeda.
- Backend juga mengembalikan ukuran frame asli dan waktu inference dalam milidetik.

### FR-05 — Bounding box overlay [P0]

- Frontend menggambar bounding box di canvas overlay yang berada tepat di atas video.
- Gunakan koordinat normalized dari backend.
- Pastikan koordinat benar ketika ukuran elemen video berubah.
- Video dan overlay harus mempertahankan rasio yang sama. Hindari kondisi `object-fit: cover` yang memotong area gambar tanpa transformasi koordinat yang sesuai.
- Tampilkan class dan confidence di dekat bounding box.
- Bersihkan overlay ketika tidak ada deteksi atau ketika kamera dihentikan.
- Styling class fire dan smoke harus dapat dibedakan; warna hanya untuk visual distinction, bukan klaim tingkat bahaya yang telah tervalidasi.

### FR-06 — Detection status [P0]

Status UI yang diperbolehkan:

- `Kamera belum dimulai`
- `Meminta izin kamera`
- `Kamera aktif`
- `Sedang memproses`
- `Api terdeteksi oleh model`
- `Asap terdeteksi oleh model`
- `Api dan asap terdeteksi oleh model`
- `Tidak ada objek target yang terdeteksi`
- `Model belum siap`
- `Koneksi backend terputus`
- `Terjadi kesalahan inference`

**Dilarang menampilkan klaim `Aman`, `Hutan aman`, atau `Tidak ada kebakaran` hanya berdasarkan tidak adanya deteksi.** Gunakan frasa `Tidak ada objek target yang terdeteksi oleh model`.

### FR-07 — Dashboard overview [P0]

Dashboard menampilkan:

- Status backend (online/offline).
- Status model (loaded/not loaded/error).
- Nama model dan model version/ID tanpa API Key.
- Runtime: ONNX CPU.
- Status kamera.
- Jumlah event fire dan smoke dalam periode aplikasi/riwayat yang dipilih.
- Jumlah event terbaru.
- Waktu inference terakhir atau rata-rata sederhana jika dihitung dari data nyata.
- Ringkasan event terbaru.
- Shortcut ke Live Detection dan Model Evaluation.

Pisahkan dengan jelas:
- **Metrik evaluasi model**: dihasilkan dari test set.
- **Statistik sesi/live detection**: jumlah prediksi/event selama aplikasi digunakan.

Jangan menyebut jumlah prediksi live sebagai akurasi model.

### FR-08 — Model evaluation page [P0]

- Sediakan halaman yang menampilkan metrik evaluasi dari file `evaluation/model_metrics.json`.
- Nilai harus berasal dari evaluasi validation/test Roboflow atau evaluasi terverifikasi lainnya.
- Jangan mengisi nilai default palsu.
- Jika file belum tersedia atau metrik tertentu tidak tersedia, tampilkan `Belum tersedia`.
- Tampilkan sumber, model version, dataset version, split (`test`/`validation`), dan tanggal evaluasi bila tersedia.
- Metrik yang dapat ditampilkan:
  - Precision
  - Recall
  - F1-score (jika tersedia atau dihitung dari precision dan recall yang valid)
  - mAP@50
  - mAP@50-95
  - AP per class (`fire`, `smoke`) bila tersedia
  - Confusion matrix sebagai gambar asli bila diekspor
  - Precision-recall curve bila tersedia
  - Training/loss chart bila tersedia
- Jelaskan bahwa object detection tidak cukup dievaluasi dengan satu angka accuracy.
- Jangan menyimpulkan kualitas model hanya dari confidence pada satu gambar.

Contoh struktur `evaluation/model_metrics.json` (isi nilai aktual, jangan gunakan angka contoh sebagai hasil):

```json
{
  "model_name": "YOLO26 Nano",
  "model_id": "project-slug/version",
  "dataset_version": "dataset-version",
  "evaluation_split": "test",
  "evaluated_at": null,
  "source": "Roboflow model evaluation",
  "metrics": {
    "precision": null,
    "recall": null,
    "f1_score": null,
    "map50": null,
    "map50_95": null
  },
  "per_class": {
    "fire": {
      "precision": null,
      "recall": null,
      "ap50": null
    },
    "smoke": {
      "precision": null,
      "recall": null,
      "ap50": null
    }
  },
  "artifacts": {
    "confusion_matrix": null,
    "precision_recall_curve": null,
    "training_results": null
  }
}
```

`null` berarti nilai belum disediakan. Frontend wajib menangani `null` dengan empty state, bukan mengubahnya menjadi 0 atau 100.

### FR-09 — Detection event history [P1]

- Buat riwayat event menggunakan SQLite.
- Jangan menyimpan satu database row untuk setiap frame ketika objek yang sama terus terlihat.
- Gabungkan deteksi berulang dengan class yang sama yang terjadi dalam jendela waktu tertentu (default 10 detik) menjadi satu event.
- Simpan:
  - ID event
  - Class (`fire`/`smoke`)
  - First seen
  - Last seen
  - Highest confidence
  - Detection count/update count
  - Review status (`unreviewed`, `confirmed`, `false_positive`)
  - Source (`webcam` atau `image_test`)
- Sediakan filter berdasarkan class, waktu, dan review status.
- Pengguna dapat menandai event sebagai `Dikonfirmasi` atau `False Positive`.
- Simpan perubahan review status di SQLite.
- Secara default jangan menyimpan raw webcam frame atau foto pengguna. Penyimpanan snapshot hanya fitur opsional/P2 dan harus dinonaktifkan secara default.

### FR-10 — Settings [P1]

Sediakan pengaturan:

- Confidence threshold (default 0.25, configurable 0.05–0.95).
- Frame interval (default 500 ms; opsi awal 500, 750, 1000 ms).
- Maximum frame width (default 640; opsi 480/640/800 sesuai performa).
- Preferensi tampilan kamera jika diperlukan.
- Tombol reset pengaturan.

Pengaturan yang mengubah inference harus disimpan di backend atau file konfigurasi lokal yang tervalidasi. API Key tidak boleh dapat dibaca atau diubah dari halaman Settings.

### FR-11 — Diagnostics [P1]

Tampilkan informasi diagnostik yang tidak mengandung secret:

- Backend status.
- Model loaded status.
- Model ID (boleh ditampilkan sebagai identifier non-secret).
- Inference backend: ONNX CPU.
- Waktu load model.
- Last inference time.
- Frame width dan height.
- Error terakhir yang aman ditampilkan.

### FR-12 — Export history [P2]

- Pengguna dapat mengunduh event history dalam CSV.
- CSV berisi event metadata, bukan API Key atau raw frames.

---

## 7. API Contract Backend

Base URL development: `http://127.0.0.1:8000`  
Prefix API: `/api/v1`

### 7.1 `GET /api/v1/health`

Tujuan: memeriksa status proses backend dan model.

Contoh response ketika model siap:

```json
{
  "status": "ok",
  "backend": "fastapi",
  "model_loaded": true,
  "runtime": "onnx-cpu"
}
```

Jika model belum siap, gunakan status yang sesuai dan HTTP status yang mencerminkan kondisi. Jangan menyatakan model ready hanya karena server HTTP menyala.

### 7.2 `GET /api/v1/model`

Contoh response:

```json
{
  "name": "YOLO26 Nano",
  "model_id": "project-slug/version",
  "runtime": "Roboflow Inference Models / ONNX CPU",
  "device": "CPU",
  "loaded": true,
  "classes": [
    { "id": 0, "name": "fire" },
    { "id": 1, "name": "smoke" }
  ],
  "load_time_ms": null
}
```

`load_time_ms` diisi dari waktu aktual startup bila diukur. Jangan hardcode angka.

### 7.3 `POST /api/v1/detections/frame`

Request:

- Content-Type: `multipart/form-data`
- Field: `file` (JPEG/PNG)
- Optional query/form value: `confidence_threshold`

Contoh response:

```json
{
  "request_id": "generated-unique-id",
  "captured_at": "2026-11-30T10:00:00Z",
  "inference_ms": 202.0,
  "image": {
    "width": 640,
    "height": 480
  },
  "detections": [
    {
      "class_id": 0,
      "class_name": "fire",
      "confidence": 0.95,
      "bbox": {
        "x_min": 0.10,
        "y_min": 0.15,
        "x_max": 0.55,
        "y_max": 0.75
      }
    }
  ]
}
```

Nilai pada contoh response hanya menjelaskan format, bukan hasil model. Koordinat bbox normalized harus berada dalam rentang 0–1 dan merepresentasikan frame yang sama dengan `image.width`/`image.height`.

Error response harus konsisten, misalnya:

```json
{
  "detail": {
    "code": "MODEL_NOT_READY",
    "message": "Model belum berhasil dimuat. Periksa status backend."
  }
}
```

Status HTTP yang disarankan:

- `200`: inference berhasil.
- `400`: file tidak valid atau gambar tidak dapat dibaca.
- `413`: ukuran upload melebihi batas.
- `422`: parameter tidak valid.
- `503`: model belum siap.
- `500`: kegagalan internal yang tidak terduga.

### 7.4 `GET /api/v1/metrics`

Mengembalikan isi evaluation metrics yang tersedia. Jika file belum ada, endpoint memberikan status `available: false` dan frontend menampilkan empty state.

### 7.5 `GET /api/v1/events`

Query params yang disarankan:

- `limit`
- `class_name`
- `review_status`
- `from`
- `to`

### 7.6 `PATCH /api/v1/events/{event_id}`

Mengubah review status menjadi `confirmed`, `false_positive`, atau `unreviewed`.

### 7.7 `GET /api/v1/settings` dan `PUT /api/v1/settings`

Membaca/mengubah konfigurasi yang aman, seperti confidence threshold dan frame interval. Jangan pernah mengembalikan API Key.

### 7.8 API docs

Aktifkan dokumentasi FastAPI di `/docs` pada environment development.

---

## 8. Database Design

Gunakan SQLite dengan path default `storage/forest_fire.db`. Buat tabel secara otomatis saat startup bila belum ada. Gunakan repository/service layer agar query tidak tersebar di route.

### 8.1 Tabel `detection_events`

| Kolom | Tipe | Keterangan |
|---|---|---|
| `id` | INTEGER/TEXT PK | ID event |
| `class_name` | TEXT | `fire` atau `smoke` |
| `first_seen_at` | TEXT ISO-8601 | Waktu deteksi pertama |
| `last_seen_at` | TEXT ISO-8601 | Waktu deteksi terakhir |
| `max_confidence` | REAL | Confidence tertinggi pada event |
| `detection_count` | INTEGER | Berapa kali terdeteksi dalam event |
| `source` | TEXT | `webcam` atau `image_test` |
| `review_status` | TEXT | `unreviewed`, `confirmed`, `false_positive` |
| `created_at` | TEXT ISO-8601 | Waktu record dibuat |
| `updated_at` | TEXT ISO-8601 | Waktu record diperbarui |

### 8.2 Tabel `app_settings`

| Kolom | Tipe | Keterangan |
|---|---|---|
| `key` | TEXT PK | Nama setting |
| `value` | TEXT | Nilai ter-serialize |
| `updated_at` | TEXT ISO-8601 | Waktu update |

Jangan menyimpan API Key ke SQLite.

### 8.3 Event aggregation

- Event baru dibuat saat class terdeteksi dan tidak ada event aktif dengan class sama dalam window 10 detik.
- Jika class yang sama terlihat kembali dalam window, perbarui `last_seen_at`, `max_confidence`, dan `detection_count`.
- Jika perlu, window aggregation dapat dikonfigurasi.
- Jangan menggabungkan `fire` dan `smoke` menjadi satu class.
- Riwayat adalah catatan hasil model yang perlu ditinjau manusia, bukan catatan kebakaran terverifikasi.

---

## 9. Frontend UX / UI Requirements

### 9.1 Layout utama [P0]

Gunakan dashboard desktop-first yang tetap responsif untuk layar lebih kecil.

Layout yang disarankan:

- Sidebar kiri untuk navigasi.
- Header atas berisi nama aplikasi, status backend/model, dan waktu lokal.
- Konten utama dengan card dan section yang konsisten.
- Gunakan istilah dan label Bahasa Indonesia.
- Visual profesional bertema monitoring lingkungan/hutan; hindari terlalu banyak efek dekoratif.
- Gunakan state loading, empty, error, dan success yang jelas.
- Hindari angka/metric palsu atau data demo yang tercampur dengan data asli.

Menu:

1. Dashboard
2. Live Detection
3. Evaluasi Model
4. Riwayat Deteksi
5. Pengaturan

### 9.2 Dashboard page [P0]

Komponen:

- Card status Backend.
- Card status Model.
- Card deteksi Fire.
- Card deteksi Smoke.
- Preview/shortcut Live Detection.
- Event terbaru.
- Ringkasan metrik model (jika tersedia).
- Informasi runtime CPU lokal.

Data kosong harus menampilkan placeholder `Belum ada data`, bukan angka acak.

### 9.3 Live Detection page [P0]

Komponen:

- Panel video kamera.
- Canvas bounding box overlay.
- Select camera device.
- Tombol Mulai Kamera dan Hentikan Kamera.
- Confidence per detection.
- Status inference.
- Inference latency dan target FPS aktual.
- Ringkasan jumlah deteksi fire/smoke pada sesi aktif.
- List deteksi terakhir.
- Informasi kecil: hasil deteksi model perlu verifikasi manusia dan bukan konfirmasi kebakaran.

States yang harus didesain:

- Idle: kamera belum aktif.
- Requesting permission.
- Camera ready.
- Model/backend unavailable.
- Processing.
- Detection found.
- No target detected.
- Permission denied.
- No camera found.
- Backend timeout/error.

### 9.4 Model Evaluation page [P0]

- Metric cards Precision, Recall, F1, mAP50, mAP50-95.
- Per-class table untuk fire dan smoke.
- Confusion matrix, PR curve, dan training chart bila artifact tersedia.
- Metadata: model version, dataset version, evaluation split, evaluation timestamp, source.
- Disclaimer: mAP/precision/recall adalah metrik evaluasi dataset, bukan jaminan performa di lingkungan nyata.
- Jika data belum tersedia, tunjukkan cara mengisi `evaluation/model_metrics.json`.

### 9.5 Detection History page [P1]

- Tabel/list event.
- Filter class, tanggal, dan review status.
- Tampilkan first seen, last seen, max confidence, count, source, review status.
- Aksi review: Konfirmasi atau Tandai False Positive.
- Empty state jika belum ada event.

### 9.6 Settings page [P1]

- Confidence threshold.
- Frame interval.
- Frame width.
- Status model dan informasi runtime.
- Link ke API docs lokal.
- Jangan menampilkan Private API Key.

---

## 10. Frontend Camera and Coordinate Handling

### 10.1 Camera lifecycle

- Gunakan `getUserMedia({ video: ... })`.
- Setelah stream diperoleh, set `video.srcObject = stream` dan tunggu metadata agar `videoWidth`/`videoHeight` tersedia.
- Stop semua tracks saat user klik stop, pindah route, atau komponen di-unmount.
- Hindari membuka kamera berulang kali saat komponen mount berkali-kali.
- Kamera harus bisa dipilih melalui `enumerateDevices()` setelah permission didapat.

### 10.2 Frame capture

- Draw video frame ke offscreen canvas.
- Resize proporsional jika sisi terpanjang melebihi konfigurasi `MAX_FRAME_WIDTH`.
- Encode JPEG quality 0.75 sebagai baseline.
- Kirim `Blob` dengan `FormData` ke API lokal.
- Gunakan satu request in-flight pada satu waktu (`isProcessing`).
- Setelah response diterima, update overlay dan status.
- Jika request belum selesai pada interval berikutnya, drop frame berikutnya.

### 10.3 Bounding box coordinate

Backend mengembalikan normalized bbox:

- `x_min`, `y_min`, `x_max`, `y_max` masing-masing 0–1.
- Frontend menggambar pada canvas dengan lebar/tinggi internal sama dengan video frame.
- Sesuaikan CSS video dan canvas agar tidak memotong/merubah aspect ratio tanpa transformasi.
- Jika layout memakai `object-fit: contain`, hitung area gambar aktual (letterbox) atau buat wrapper yang mempertahankan aspect ratio sehingga video dan canvas sejajar.
- Uji pada ukuran viewport berbeda agar box tidak bergeser.

---

## 11. Performance Requirements

Target ini merupakan target prototipe yang harus diukur, bukan jaminan:

- Laptop target: Windows, RAM 8 GB, AMD Ryzen 3 7000 Series, integrated graphics.
- Inference device: CPU.
- Default input width: maksimal 640 px.
- Default processing interval: 500 ms (sekitar 2 request/detik sebagai target awal).
- Hanya satu inference request pada satu waktu.
- Tidak ada frame queue yang menumpuk.
- Model hanya dimuat sekali per backend process.
- Model load time dan inference time dicatat bila tersedia.
- Preview video harus tetap tampil meski inference lebih lambat.
- Jika CPU/RAM tinggi atau UI tersendat, turunkan interval ke 750–1000 ms atau width ke 480 px.
- Jangan menjanjikan real-time 30 FPS.
- Catat median/average inference latency dari pengujian, jangan hanya satu pengukuran.

### 11.1 Kriteria performa MVP

- Backend siap tanpa error setelah model berhasil dimuat.
- Aplikasi dapat melakukan sekitar 1–2 inference/detik pada kondisi uji laptop, bergantung latency aktual.
- Selama request berjalan, tidak terjadi penumpukan request.
- Penggunaan memori tidak meningkat terus-menerus saat webcam berjalan 5 menit.
- Kamera dapat dihentikan dan resource dilepas dengan benar.

---

## 12. Security, Privacy, and Safety

### 12.1 Secrets

- Private API Key hanya boleh ada di root `.env` yang digunakan backend.
- `.env` wajib masuk `.gitignore`.
- Buat `.env.example` dengan placeholder, tanpa key asli.
- Jangan expose key melalui `VITE_*`, response API, browser console, frontend source, screenshots, atau logs.
- Jangan pernah meminta user menempelkan API Key ke chat atau repository.
- Jika key pernah terekspos, sarankan revoke/rotate.

### 12.2 Network

- Backend default bind ke `127.0.0.1`, bukan `0.0.0.0`.
- CORS allowlist hanya origin development frontend yang diperlukan.
- Jangan mengaktifkan akses LAN/public tanpa autentikasi dan konfigurasi keamanan tambahan.
- Jangan gunakan Hosted API untuk setiap frame.

### 12.3 Image privacy

- Raw webcam frame hanya diproses di memori dan tidak disimpan secara default.
- Jangan menulis gambar webcam ke disk tanpa fitur/izin eksplisit.
- Detection event menyimpan metadata saja.
- Jangan mengirim gambar ke layanan pihak ketiga.

### 12.4 Safety language

Model adalah prototipe akademik. Prediksi dapat salah, misalnya senter/lampu dianggap api atau asap normal tidak terdeteksi.

- Gunakan `terdeteksi oleh model` atau `indikasi deteksi`.
- Jangan menampilkan `aman` atau `tidak terjadi kebakaran`.
- Event harus dapat ditandai false positive oleh pengguna.
- Jangan mengaktifkan sirene, emergency call, atau notifikasi publik.
- Tambahkan disclaimer bahwa hasil membutuhkan verifikasi manusia dan bukan sistem peringatan dini operasional.

---

## 13. Error Handling

| Kondisi | Perilaku backend/frontend |
|---|---|
| `.env` tidak ditemukan | Backend menampilkan error konfigurasi yang jelas; jangan cetak key |
| Model gagal dimuat | Health menunjukkan `model_loaded: false`; inference 503 |
| Cache model belum ada | Berikan info bahwa load pertama dapat membutuhkan internet |
| Webcam permission denied | Tampilkan instruksi mengizinkan kamera di browser |
| Webcam tidak tersedia | Tampilkan pilihan memeriksa koneksi/perangkat kamera |
| Backend tidak berjalan | Dashboard menampilkan offline dan tombol retry |
| Gambar corrupt | API 400 dengan pesan validasi |
| File terlalu besar | API 413 |
| Inference timeout | Frontend menampilkan error dan memungkinkan retry |
| Response kosong | Tampilkan tidak ada objek target yang terdeteksi oleh model |
| Kelas tidak dikenal | Log warning dan jangan salah label menjadi fire/smoke |
| SQLite error | Log error; jangan membuat event seolah-olah berhasil tersimpan |

Jangan pernah mengembalikan stack trace atau secret pada response frontend.

---

## 14. Environment and Dependencies

### 14.1 Root `.env`

Contoh (gunakan nilai lokal milik pemilik proyek; jangan isi key ke dokumentasi/repository):

```env
ROBOFLOW_API_KEY=replace_with_private_key
ROBOFLOW_MODEL_ID=project-slug/version

APP_HOST=127.0.0.1
APP_PORT=8000
MODEL_CONFIDENCE=0.25
CAMERA_FRAME_INTERVAL_MS=500
MAX_FRAME_WIDTH=640
MAX_UPLOAD_SIZE_MB=5
DATABASE_PATH=storage/forest_fire.db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### 14.2 `.env.example`

Buat file contoh dengan placeholder yang tidak valid:

```env
ROBOFLOW_API_KEY=your_private_api_key_here
ROBOFLOW_MODEL_ID=your-project-slug/1
APP_HOST=127.0.0.1
APP_PORT=8000
MODEL_CONFIDENCE=0.25
CAMERA_FRAME_INTERVAL_MS=500
MAX_FRAME_WIDTH=640
MAX_UPLOAD_SIZE_MB=5
DATABASE_PATH=storage/forest_fire.db
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### 14.3 Backend dependencies

Agent harus memeriksa package yang sudah terpasang di `.venv` sebelum menginstal ulang. `backend/requirements.txt` sekurang-kurangnya mencantumkan package yang memang dipakai:

- `fastapi`
- `uvicorn[standard]`
- `python-multipart`
- `python-dotenv`
- `opencv-python`
- `supervision`
- `inference-models[onnx-cpu]`
- `pytest` dan `httpx` untuk testing (dev)

Jangan menginstal `ultralytics` hanya karena nama model YOLO. Runtime saat ini adalah Roboflow Inference Models yang telah berhasil diuji.

### 14.4 Frontend dependencies

Minimum:

- `vue`
- `vue-router`
- `vite`
- `typescript` (bila project menggunakan TS)
- `bootstrap` (jika dipakai untuk styling)
- `chart.js` dan wrapper Vue hanya bila chart memang dibutuhkan

Gunakan dependency yang sudah tersedia sebelum menambah package baru.

---

## 15. Local Development Commands

### 15.1 Backend

Dari root project, buka PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Jika struktur import yang dipilih berbeda, sesuaikan command secara konsisten dan dokumentasikan. Jangan membuat perintah yang hanya bekerja dari satu current working directory tanpa menjelaskannya.

Backend docs:

`http://127.0.0.1:8000/docs`

### 15.2 Frontend

Terminal kedua:

```powershell
cd frontend
npm install
npm run dev
```

Frontend default:

`http://localhost:5173`

### 15.3 Frontend environment

`frontend/.env.example`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1
```

Frontend boleh menyimpan base URL, tetapi **tidak boleh** menyimpan Roboflow Private API Key.

---

## 16. Testing Strategy

### 16.1 Backend unit tests

- Config dapat membaca `.env`.
- API Key tidak muncul pada response.
- Class mapping `0=fire`, `1=smoke` sesuai metadata model.
- Normalisasi bbox menghasilkan koordinat 0–1.
- Confidence filtering berjalan.
- Invalid image ditolak.
- Model-not-ready menghasilkan 503.
- Model di-load sekali, bukan per request.
- Event aggregation menggabungkan deteksi berulang.
- Null/metrics unavailable ditangani dengan benar.

### 16.2 Backend integration tests

- `GET /health`.
- `GET /model`.
- `POST /detections/frame` memakai image fixture kecil.
- `GET /metrics` ketika file metrics ada dan belum ada.
- `GET /events` dan update review status.
- SQLite dibuat dan dapat dibaca kembali.

Mock model pada unit/integration tests biasa agar test tidak selalu mengunduh model. Sediakan satu manual integration test untuk model nyata.

### 16.3 Frontend tests / manual acceptance

- Dashboard dapat dibuka.
- Backend offline ditampilkan dengan benar.
- Permission kamera dapat diminta.
- Camera start/stop berfungsi.
- Kamera dihentikan saat pindah route.
- Frame hanya dikirim satu per satu, tidak menumpuk.
- Detection overlay sejajar dengan video pada berbagai ukuran.
- Tidak ada detection menghasilkan status yang benar.
- Error backend tidak mematikan preview video.
- Model evaluation page tidak mengarang metrik.
- Review false positive tersimpan.

### 16.4 End-to-end demo

1. Jalankan backend.
2. Pastikan model loaded.
3. Jalankan frontend.
4. Buka Live Detection.
5. Izinkan webcam.
6. Jalankan deteksi.
7. Uji dengan gambar/video hutan yang telah disediakan dan skenario non-fire (misalnya senter/lampu) untuk mengamati false positive.
8. Tandai false positive di riwayat.
9. Hentikan kamera.
10. Pastikan event tetap tersedia di history setelah refresh.

---

## 17. Milestones dan Implementation Plan

Agent harus menyelesaikan milestone secara berurutan. Setelah tiap milestone, jalankan tes yang relevan dan laporkan file yang dibuat/diubah serta perintah untuk menguji.

### Milestone 0 — Project audit

**Tujuan:** memahami project existing sebelum mengubah kode.

Tasks:

- Periksa struktur folder project saat ini.
- Periksa `.env`, `.gitignore`, `.venv`, `test_model.py`, dan `test_webcam.py` tanpa menampilkan isi secret.
- Pastikan package `inference-models`, `opencv-python`, `supervision`, `python-dotenv` tersedia di environment.
- Pastikan pemanggilan model dan hasil inference sesuai skrip yang sudah berhasil.
- Jangan melakukan training ulang.
- Buat catatan perbedaan struktur existing dengan struktur target.

Acceptance:

- Kedua skrip uji lama tidak dihapus.
- Tidak ada API Key dalam output log atau source frontend.
- Agent mengetahui cara menjalankan backend dari root.

### Milestone 1 — Backend foundation and model service [P0]

Tasks:

- Buat FastAPI app dan lifespan.
- Tambahkan konfigurasi environment.
- Buat model service singleton.
- Load model ONNX CPU sekali saat startup.
- Buat health dan model endpoints.
- Tambahkan CORS localhost frontend.
- Tambahkan logging tanpa secret.

Acceptance:

- Backend dapat start.
- `/api/v1/health` dan `/api/v1/model` memberikan status benar.
- Log menyatakan model loaded atau error.
- Model tidak di-load ulang untuk setiap request.

### Milestone 2 — Local detection API [P0]

Tasks:

- Buat frame upload endpoint.
- Validasi upload.
- Decode image dengan OpenCV.
- Jalankan inference menggunakan object model singleton.
- Konversi result ke Supervision Detections.
- Terapkan class mapping dan confidence filtering.
- Return normalized bounding boxes dan inference latency.
- Tambahkan unit/integration tests.

Acceptance:

- Image lokal yang sama dengan `test_model.py` dapat diuji melalui endpoint.
- Struktur detection response konsisten.
- Frame tidak disimpan atau dikirim ke cloud.

### Milestone 3 — Frontend shell and dashboard [P0]

Tasks:

- Buat Vue 3 + Vite frontend.
- Buat layout sidebar/header.
- Buat router dan lima halaman dasar.
- Buat API client terpusat.
- Buat dashboard status backend/model.
- Terapkan loading/empty/error states.

Acceptance:

- Frontend dapat membuka backend status.
- Navigation bekerja.
- Tidak ada mock metrics/prediction yang disajikan sebagai data real.

### Milestone 4 — Browser webcam + live detection [P0]

Tasks:

- Implementasikan `useCamera`.
- Implementasikan preview video.
- Implementasikan camera selector.
- Implementasikan frame capture dan JPEG compression.
- Implementasikan scheduler interval dengan satu in-flight request.
- Kirim frame ke endpoint local.
- Render bounding box overlay.
- Tampilkan class, confidence, latency, FPS, dan status.
- Pastikan stop/unmount melepas kamera dan timer.

Acceptance:

- Webcam laptop bekerja di browser.
- Deteksi menggunakan backend CPU lokal.
- Tidak ada request Hosted API.
- Preview tetap berjalan saat inference lebih lambat.
- Tidak ada memory leak/request backlog dalam uji 5 menit.

### Milestone 5 — Model evaluation page [P0]

Tasks:

- Definisikan format `evaluation/model_metrics.json`.
- Buat metrics service dan endpoint.
- Tampilkan metrics dan metadata.
- Tampilkan confusion matrix/PR curve jika file tersedia.
- Tampilkan empty state saat nilai belum diinput.

Acceptance:

- Nilai hanya berasal dari file hasil evaluasi yang diberikan.
- Nilai null ditampilkan sebagai belum tersedia.
- UI membedakan model metrics dan live detection counts.

### Milestone 6 — Detection history and review [P1]

Tasks:

- Buat SQLite schema.
- Implementasikan event aggregation.
- Persist event metadata.
- Buat history endpoint.
- Buat UI filter dan review status.
- Izinkan user menandai false positive.

Acceptance:

- Detection berulang tidak menghasilkan satu row per frame.
- False positive dapat ditandai dan status tersimpan.
- Raw webcam frames tidak disimpan secara default.

### Milestone 7 — Settings and diagnostics [P1]

Tasks:

- Confidence threshold setting.
- Frame interval setting.
- Frame width setting.
- Diagnostics panel.
- Safe validation dan persistence.

Acceptance:

- Setting diterapkan ke request berikutnya.
- API Key tidak tampil.
- Invalid setting ditolak dengan pesan yang jelas.

### Milestone 8 — QA, performance, and polish [P0]

Tasks:

- Jalankan seluruh test suite.
- Tes webcam setidaknya 5 menit.
- Ukur inference latency.
- Periksa CPU/RAM di Task Manager.
- Uji error states.
- Uji ukuran viewport.
- Perbaiki overlay alignment.
- Pastikan kamera berhenti saat route berubah.
- Pastikan backend start/stop bisa diulang tanpa lock file/camera.
- Buat README dengan perintah setup dan run.

Acceptance:

- Alur demo dari start backend sampai stop camera dapat diulang.
- Tidak ada secret ter-commit.
- Error dan keterbatasan didokumentasikan.

### Milestone 9 — Presentation readiness [P1]

Tasks:

- Tambahkan ringkasan tujuan dan arsitektur ke README.
- Dokumentasikan supervised learning, dataset classes, preprocessing, model, dan local inference.
- Masukkan metrik evaluasi nyata.
- Siapkan test scenario fire, smoke, fire+smoke, dan negative scene.
- Dokumentasikan false positive (misalnya senter terdeteksi sebagai fire) dan rencana perbaikan dataset.
- Buat demo flow yang dapat diulang.

Acceptance:

- Presenter dapat menjelaskan alur dataset → training → evaluation → local inference → web dashboard.
- Tidak ada klaim akurasi atau kemampuan operasional yang tidak didukung data.

---

## 18. Acceptance Criteria Global

Produk MVP dianggap selesai bila seluruh kriteria P0 berikut terpenuhi:

1. Backend FastAPI dapat berjalan lokal.
2. Model YOLO26 Nano dimuat sekali menggunakan Roboflow Inference Models dan ONNX CPU.
3. API Key hanya berada di backend `.env`.
4. Frontend Vue dapat mengakses webcam laptop.
5. Frontend dapat mengirim frame ke FastAPI lokal.
6. Backend mengembalikan class, confidence, bbox, dan latency.
7. Frontend menampilkan bounding box pada video dengan koordinat tepat.
8. User bisa start/stop webcam tanpa meninggalkan camera track.
9. Status backend dan model ditampilkan secara benar.
10. Halaman evaluasi menampilkan metrik asli atau empty state, bukan data palsu.
11. Aplikasi tidak mengirim frame ke Roboflow Hosted API.
12. UI tidak menyatakan kondisi aman hanya karena tidak ada prediksi.
13. Aplikasi dapat dijalankan ulang setelah VS Code ditutup tanpa perlu mengetik ulang API Key; `.env` dibaca otomatis.
14. README menjelaskan setup dan perintah menjalankan aplikasi.

---

## 19. Known Limitations and Model Improvement Backlog

### 19.1 Known limitations

- Dataset dan anotasi mungkin belum mencakup variasi lingkungan yang cukup.
- Model pernah salah mengklasifikasikan senter sebagai `fire` (false positive).
- Objek asap tipis/jauh dapat luput terdeteksi.
- Confidence score bukan probabilitas akurasi keseluruhan model.
- Performa CPU laptop lebih rendah dibanding GPU dedicated.
- Webcam ruangan tidak merepresentasikan seluruh kondisi hutan.
- Model hanya mendeteksi kelas yang dipelajari dari dataset.

### 19.2 Dataset improvement backlog

Ini bukan pekerjaan yang harus menghalangi pembangunan web MVP, tetapi perlu dicatat untuk iterasi ML berikutnya:

- Tambahkan negative images: senter, lampu kendaraan, lampu jalan, matahari terbenam, cahaya pantulan, kabut, awan, debu, dan latar hutan tanpa api/asap.
- Tambahkan variasi api kecil/besar, asap tipis/tebal, jarak kamera, siang/malam, cuaca, dan sudut pandang.
- Audit bounding box yang terlalu besar/kecil atau salah posisi.
- Pastikan kelas fire dan smoke tidak tertukar.
- Hindari kebocoran data antar train/validation/test, khususnya frame dari video yang sama.
- Seimbangkan data per class dan sertakan negative scenes pada split yang tepat.
- Jalankan ulang training hanya sebagai eksperimen terpisah dan bandingkan hasil pada test set yang tidak digunakan untuk tuning.
- Laporkan false positive dan false negative; jangan hanya mengoptimalkan confidence threshold.

### 19.3 False positive workflow

- Live detection tetap menampilkan prediksi sesuai model.
- Pengguna dapat menandai event sebagai false positive.
- Review status dipakai sebagai catatan audit, bukan otomatis menjadi label training.
- Jangan otomatis memasukkan frame false positive ke dataset tanpa proses verifikasi anotasi.

---

## 20. Instruksi Khusus untuk AI Coding Agent

Agent wajib mengikuti instruksi ini:

1. **Audit sebelum coding.** Baca struktur project dan skrip yang sudah berhasil terlebih dahulu.
2. **Jangan mengulang training.** Model sudah dilatih di Roboflow.
3. **Jangan mengganti model runtime.** Pertahankan `inference-models` + ONNX CPU kecuali ditemukan alasan kompatibilitas yang dapat dibuktikan.
4. **Jangan membuat Hosted API inference.** Semua frame harus diproses di backend lokal.
5. **Jangan expose secret.** Private API Key hanya untuk backend dan tidak boleh masuk frontend.
6. **Jangan hapus skrip yang sudah berhasil.** `test_model.py` dan `test_webcam.py` adalah baseline pembanding.
7. **Jangan membuat mock data yang terlihat seperti data asli.** Untuk fitur yang belum ada datanya, gunakan empty state.
8. **Jangan mengarang metrik.** Ambil nilai dari artifact evaluation yang nyata.
9. **Jaga resource laptop.** Gunakan CPU, frame resize, interval 500 ms sebagai baseline, dan satu request in-flight.
10. **Jangan menyimpan frame webcam secara default.** Simpan metadata event saja.
11. **Jaga pemisahan layer.** Jangan menaruh seluruh logic model, API, database, dan camera state dalam satu file besar.
12. **Gunakan Vue 3 Composition API.** Pilih `<script setup>` dan composables untuk camera/detection logic.
13. **Jangan mengubah konfigurasi global tanpa alasan.** Gunakan CSS scoped atau komponen styling yang terisolasi.
14. **Jelaskan setiap milestone.** Setelah mengerjakan milestone, laporkan file yang berubah, command untuk menjalankan, test yang telah dilakukan, serta hal yang belum selesai.
15. **Jangan menganggap deteksi sebagai konfirmasi kebakaran.** Gunakan wording indikatif dan sediakan review false positive.
16. **Tidak perlu bertanya ulang untuk informasi yang sudah ada di dokumen.** Jika ada nilai yang memang belum diketahui, buat konfigurasi placeholder dan dokumentasikan asumsi tanpa mengarang nilainya.
17. **Jangan mengerjakan seluruh milestone sekaligus dalam satu perubahan besar.** Selesaikan secara bertahap, tes, lalu lanjutkan.

### 20.1 First task for the agent

Mulai hanya dengan **Milestone 0 — Project audit**. Jangan langsung membuat seluruh frontend dan backend sebelum memeriksa implementasi lokal yang sudah berhasil.

Setelah audit, agent harus memberikan:

- Ringkasan struktur project saat ini.
- File yang sudah ada dan harus dipertahankan.
- Daftar dependency yang sudah terpasang.
- Konfirmasi pola pemuatan model yang akan digunakan.
- Rencana file yang akan dibuat pada Milestone 1.

Setelah itu lanjutkan Milestone 1, kemudian ikuti urutan pada dokumen.

---

## 21. Demo Script untuk Presentasi

Alur presentasi yang disarankan:

1. Jelaskan supervised learning dan dua class: fire dan smoke.
2. Tampilkan contoh dataset beserta bounding box.
3. Jelaskan training YOLO26 Nano melalui Roboflow.
4. Tampilkan metrik evaluasi yang benar-benar diperoleh dari test set.
5. Jelaskan local inference: Roboflow Inference Models + ONNX CPU.
6. Jalankan FastAPI dan tunjukkan model status loaded.
7. Buka dashboard Vue.
8. Mulai webcam dan tampilkan prediksi.
9. Uji gambar/video yang berisi api, asap, gabungan api-asap, serta negative scene.
10. Tunjukkan riwayat deteksi dan tandai contoh false positive.
11. Jelaskan keterbatasan dataset, model, dan CPU laptop serta rencana perbaikannya.

**Pernyataan yang tepat untuk presentasi:**

> Sistem ini merupakan prototipe supervised object detection untuk mengenali indikasi visual api dan asap. Model YOLO26 Nano telah dilatih menggunakan dataset beranotasi bounding box melalui Roboflow, kemudian dijalankan secara lokal menggunakan ONNX CPU. Website berfungsi sebagai interface untuk webcam, inference, visualisasi prediksi, dan evaluasi model. Hasil deteksi masih memerlukan verifikasi manusia dan belum ditujukan sebagai sistem peringatan dini operasional.

---

## 22. Definition of Done

PRD ini dianggap terpenuhi ketika:

- Semua acceptance criteria MVP pada Bagian 18 lulus.
- Milestone 0–5 selesai.
- Milestone 6–9 diselesaikan sesuai ruang lingkup dan waktu proyek; fitur P1 dapat diprioritaskan setelah MVP stabil.
- Aplikasi dapat dijalankan dengan perintah yang terdokumentasi.
- `test_model.py` dan `test_webcam.py` tetap berfungsi.
- README, `.env.example`, `.gitignore`, dan test tersedia.
- Semua metrik dan hasil deteksi ditampilkan secara jujur tanpa data fiktif.

**Akhir dokumen PRD.**
