# CoffeeSpec AI Web

Prototipe web deteksi kecacatan biji kopi dengan Flask + Ultralytics YOLOv8.

## Isi
- Dashboard bergaya coffee-lab
- Upload gambar dan preview
- Confidence threshold
- Hasil deteksi dengan bounding box dan confidence
- Riwayat scan lokal (SQLite)
- Ekspor riwayat CSV
- Panduan, pengaturan, halaman tentang
- Layout responsif untuk desktop dan mobile

## Cara memasang ke project dataset yang sudah ada
1. Backup `app.py` lama jika ingin menyimpannya.
2. Ekstrak isi ZIP ini ke folder project yang sama dengan `data.yaml` dan folder `runs`.
3. Pastikan model ada di:
   `runs/detect/coffee_beans_yolov8n/weights/best.pt`
4. Jalankan di terminal:
   `python -m pip install flask ultralytics`
5. Jalankan:
   `python app.py`
6. Buka `http://127.0.0.1:5000`

## Catatan
- Prototipe ini tidak mempunyai login/register sungguhan; halaman ini tidak mengklaim autentikasi.
- Riwayat disimpan lokal di `coffee_history.db`.
- Jangan publikasikan server debug Flask ke internet. Untuk deployment, matikan debug dan gunakan server produksi.
- Model berjalan pada CPU, jadi inferensi dapat memerlukan waktu.
