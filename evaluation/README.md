# Evaluasi Model

## Model aktif v3

Model tetap YOLO26 Nano v3. Bobot tidak dilatih ulang. Aplikasi mengirim ambang keyakinan ke model dan menggunakan `supervision.Detections.with_nms` untuk menyaring kotak yang saling menutupi dalam kelas yang sama. Ambang IoU 0,50 dipilih karena pada 314 gambar validasi jumlah objek benar tetap 318 api dan 197 asap, sementara prediksi salah berkurang. Penyapuan ambang keyakinan pada validasi setelah NMS memilih 25% dengan F1 makro 79,66%.

Perbandingan berikut memakai 157 gambar uji Dataset.v2i.yolo26, 210 objek api dan 120 asap. Ambang keyakinan 25% dan IoU pencocokan 0,50 sama untuk kedua kondisi. Pengujian lewat fungsi inferensi aplikasi menghasilkan hitungan yang sama dengan perhitungan dari prediksi tersimpan.

| Kelas | Kondisi | Benar | Prediksi salah | Terlewat | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Api | Sebelum | 148 | 64 | 62 | 69,81% | 70,48% | 70,14% |
| Api | Sesudah | 146 | 44 | 64 | 76,84% | 69,52% | 73,00% |
| Asap | Sebelum | 97 | 41 | 23 | 70,29% | 80,83% | 75,19% |
| Asap | Sesudah | 97 | 22 | 23 | 81,51% | 80,83% | 81,17% |
| Makro | Sebelum | | | | 70,05% | 75,66% | 72,67% |
| Makro | Sesudah | | | | 79,17% | 75,18% | 77,09% |

Ini adalah pembanding lokal pada gambar statis. Belum diketahui apakah model v3 pernah melihat gambar uji dataset v2 selama pelatihan. Angka prediksi salah menghitung kotak, sehingga tidak langsung mengukur frekuensi alarm palsu dari kamera. Dua objek api tambahan terlewat. Sebelum dipakai di lapangan, uji dengan data baru dari lokasi dan waktu berbeda, termasuk kabut, cahaya lampu, pantulan, api kecil dan asap jauh. Pisahkan data latih, validasi, dan uji berdasarkan lokasi atau rekaman agar frame berdekatan tidak tercampur.

### Reproduksi

Jalankan dari root proyek dengan konfigurasi model di `.env`. Repositori publik berisi laporan agregat. Untuk membuat cache prediksi lokal, arahkan `EVAL_DATASET` ke salinan dataset v2 yang Anda miliki dan jalankan evaluasi dengan `--force`. Dataset harus memiliki `valid` dan `test`, masing-masing dengan `images/*.jpg` dan `labels/*.txt`. Label kosong mewakili gambar negatif. Setelah cache tersedia di `evaluation/raw/`, jalankan kembali tanpa `--force` untuk menghitung ulang laporan dari cache.

```powershell
$env:EVAL_DATASET = "$HOME\Downloads\Dataset.v2i.yolo26"
.\.venv\Scripts\python.exe evaluation/run_evaluation.py --force
.\.venv\Scripts\python.exe evaluation/run_evaluation.py
```

## Arsip model v2

Sumber: halaman **Evaluate** model Roboflow, project `forest-fire-detection-j2lvr` version 2, confidence threshold **35%**.

## Metrik keseluruhan

| Metrik | Nilai | Sumber |
|---|---|---|
| Precision | 82.6% | Production Metrics Explorer |
| Recall | 74.9% | Production Metrics Explorer |
| F1 | 78.5% | Production Metrics Explorer (dilaporkan langsung) |
| mAP@50 | 78.8% | Mean Average Precision chart (All Classes) |
| mAP@75 | 54.1% | Mean Average Precision chart |
| mAP@50-95 | 51.5% | Mean Average Precision chart |

## mAP@50 per ukuran objek

| Ukuran | mAP@50-95 | mAP@50 | mAP@75 |
|---|---|---|---|
| Small (< 1.024 px²) | 13.1% | 31.7% | 5.2% |
| Medium (1.024–9.216 px²) | 32.3% | 57.1% | 29.7% |
| Large (≥ 9.216 px²) | 58.6% | 88.3% | 63.0% |

Objek kecil masih lemah. Ini relevan untuk asap tipis/jauh, sesuai known limitation di PRD 19.1.

## Per kelas

| Kelas | AP@50 | Precision | Recall |
|---|---|---|---|
| all | 80.0% | — | — |
| fire | 74.0% | tidak dilaporkan | tidak dilaporkan |
| smoke | 87.0% | tidak dilaporkan | tidak dilaporkan |

AP@50 per kelas berasal dari tab **Average Precision by Class → Test Set**.

Catatan angka yang berbeda: mAP@50 keseluruhan tertulis **78.8%** di chart mAP, sedangkan baris `all` di tabel per kelas tertulis **80.0%**. Rata-rata sederhana fire+smoke = (74 + 87) / 2 = 80.5%, jadi 80.0% kemungkinan rata-rata tidak berbobot, sedangkan 78.8% adalah COCO-style yang memperhitungkan ukuran objek. Keduanya dilaporkan apa adanya, tidak dirata-ratakan ulang.

Precision/Recall per kelas **tidak** dilaporkan terpisah oleh Roboflow. Nilainya sengaja dibiarkan `null`, bukan dihitung ulang dengan metode lain yang bisa menimbulkan angka berbeda dari laporan resmi.

## Confusion matrix (threshold 35%)

| Kelas (ground truth) | Benar | Tidak terdeteksi | Deteksi palsu | Tertukar kelas |
|---|---|---|---|---|
| fire | 145 | 65 | 31 | 0 |
| smoke | 97 | 23 | 20 | 0 |

- Baris `False Pos.` (31 fire, 20 smoke) = objek latar yang diprediksi sebagai fire/smoke.
- Tidak ada fire yang diprediksi sebagai smoke, dan sebaliknya.
- Total objek fire pada set evaluasi = 145 + 65 = 210; smoke = 97 + 23 = 120.
- Recall fire dari matrix = 145/210 = 69.0%, smoke = 97/120 = 80.8%. Angka ini **tidak** sama dengan recall keseluruhan 74.9% karena beda metode agregasi. Yang ditampilkan di UI adalah angka resmi Roboflow.

## Grafik (folder `evaluation/artifacts/`)

| File | Isi |
|---|---|
| `map-chart.png` | mAP@50/75/50-95 keseluruhan + per ukuran objek |
| `production-metrics.png` | Kurva F1 / Precision / Recall vs threshold, titik optimal 35% |
| `ap-by-class.png` | AP@50 per kelas, test set |
| `confusion-matrix-fire.png` | Confusion matrix, baris fire |
| `confusion-matrix-smoke.png` | Confusion matrix, baris smoke |
| `training-performance.png` | mAP per epoch (naik lalu stabil di ~78–80%) |
| `training-losses.png` | Box loss, class loss, object loss per epoch |

Belum tersedia: precision-recall curve terpisah. Production Metrics Explorer sudah memuat kurva precision/recall terhadap threshold, jadi grafik PR khusus tidak wajib.

## Independent per-class evaluation (dihitung lokal)

File: `evaluation/independent_metrics.json`, dibuat oleh `evaluation/run_evaluation.py`.
Sumber: model yang sama (`inference-models` + ONNX CPU, `CPUExecutionProvider`), dataset lokal
`Dataset.v2i.yolo26`, **split test** (157 gambar, tidak dipakai saat training).

| Kelas | TP | FP | FN | Precision | Recall | F1 |
|---|---|---|---|---|---|---|
| fire | 146 | 32 | 64 | 82.0% | 69.5% | 75.3% |
| smoke | 97 | 22 | 23 | 81.5% | 80.8% | 81.2% |
| macro | | | | 81.8% | 75.2% | 78.2% |
| micro | 243 | 54 | 87 | 81.8% | 73.6% | 77.5% |

Metodologi:
- Confidence threshold **0.35** dipilih dari split validation (maksimalkan macro F1 pada IoU 0.50),
  lalu dipakai sekali pada test split. Inference dijalankan dengan confidence floor 0.05 agar
  threshold tidak dibatasi filter bawaan model.
- IoU threshold **0.50**, matching one-to-one greedy per kelas (prediksi diurutkan confidence menurun,
  tiap ground truth hanya boleh dipasangkan sekali).
- Precision = TP/(TP+FP), Recall = TP/(TP+FN), F1 = 2PR/(P+R).
- Cross-check dengan `supervision` (versi tercatat di JSON) memberi angka identik.
- Raw predictions disimpan di `evaluation/raw/predictions_{valid,test}.json` supaya metrik bisa
  dihitung ulang tanpa inference. Arsip v2 dipertahankan terpisah dari pengujian v3.

Kenapa berbeda dari angka Roboflow: Roboflow memakai mAP COCO-style (rata-rata 10 IoU threshold,
AP dari kurva PR) dan Precision/Recall agregat All Classes; evaluasi lokal memakai satu threshold
tetap, satu IoU, dan hitung langsung dari TP/FP/FN per kelas. Dua metode berbeda, angkanya tidak
dipaksa sama. Kedua bagian ditampilkan terpisah di halaman Evaluasi Model.

## Cara memperbarui

1. Ganti screenshot di `evaluation/artifacts/`.
2. Perbarui angka di `evaluation/model_metrics.json`.
3. Refresh halaman Evaluasi Model.

`null` berarti belum tersedia dan ditampilkan sebagai teks, bukan angka 0.
