# Brightness Control With Hand Detaction

Aplikasi pengatur kecerahan layar laptop menggunakan gestur tangan melalui webcam, tanpa menyentuh keyboard maupun trackpad.

## Tentang Proyek

**Brightness Control With Hand Detaction** adalah aplikasi yang memungkinkan pengguna mengatur **kecerahan layar** menggunakan gestur tangan yang ditangkap lewat kamera (webcam) laptop. Program ini dikembangkan dari proyek UTS sebelumnya dengan banyak peningkatan pada akurasi, kenyamanan, dan efisiensi daya.

Aplikasi ini berguna ketika tangan sedang tidak bisa menyentuh laptop, misalnya saat **memasak, bekerja di bengkel, atau tangan sedang kotor**.

## Fitur Utama

| Fitur | Penjelasan |
|---|---|
| **Kontrol kecerahan real-time** | Cubit dan renggangkan ibu jari dengan telunjuk untuk menurunkan atau menaikkan kecerahan. |
| **Rasio relatif terhadap ukuran tangan** | Jarak jari dibagi ukuran tangan, jadi hasilnya tetap konsisten walau tangan didekatkan atau dijauhkan dari kamera (versi UTS memakai piksel mentah). |
| **Mesin keadaan (state machine)** | Empat mode: `STANDBY`, `AKTIF`, `TERKUNCI`, dan `KALIBRASI`. |
| **Kunci dengan kepalan** | Kepalkan tangan untuk mengunci nilai agar tidak berubah tanpa sengaja. |
| **Mode pickup** | Kontrol baru aktif setelah jari dicocokkan dengan nilai saat ini, jadi layar tidak meloncat tiba-tiba. |
| **Filter One Euro** | Penghalus gerakan yang stabil saat tangan diam dan tetap responsif saat tangan bergerak. |
| **Hemat daya** | FPS diturunkan otomatis saat `STANDBY` (5 FPS) dan `TERKUNCI` (10 FPS). |
| **Bangunkan layar** | Telapak terbuka di mode standby akan menyalakan layar yang mati. |
| **Kalibrasi pribadi** | Sesuaikan rentang cubitan jari dengan ukuran tangan masing-masing, hasilnya tersimpan otomatis. |
| **Umpan balik bunyi** | Bip pendek setiap mode berubah, berguna saat program jalan tanpa jendela. |
| **Mode tanpa jendela & autostart** | Jalan di background dan otomatis aktif tiap login Windows. |

## Daftar Gestur

| Gestur | Ditahan | Aksi |
|---|:---:|---|
| **Telapak terbuka** (saat `STANDBY` / `TERKUNCI`) | 1 detik | Layar menyala dan masuk mode **AKTIF** |
| **Cubit / renggangkan** ibu jari dan telunjuk (saat `AKTIF`) | — | Mengatur **kecerahan** layar |
| **Kepalan** (saat `AKTIF`) | 1,5 detik | Masuk mode **TERKUNCI** |
| **Tangan tidak terlihat** (saat `AKTIF`) | 10 detik | Kembali ke mode **STANDBY** |

### Alur Mode

```mermaid
stateDiagram-v2
    [*] --> STANDBY
    STANDBY --> AKTIF: Telapak terbuka 1 dtk
    AKTIF --> TERKUNCI: Kepalan 1,5 dtk
    TERKUNCI --> AKTIF: Telapak terbuka 1 dtk
    AKTIF --> STANDBY: Tangan hilang 10 dtk
    AKTIF --> KALIBRASI: Tekan C
    STANDBY --> KALIBRASI: Tekan C
    TERKUNCI --> KALIBRASI: Tekan C
    KALIBRASI --> AKTIF: Selesai
```

## Teknologi yang Digunakan

- **[Python](https://www.python.org/)**: bahasa pemrograman utama
- **[MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)**: mendeteksi 21 titik landmark tangan
- **[OpenCV](https://opencv.org/)**: menangkap video kamera dan menampilkan antarmuka (HUD)
- **[NumPy](https://numpy.org/)**: perhitungan geometri tangan
- **[screen-brightness-control](https://github.com/Crozzers/screen_brightness_control)**: membaca dan mengatur kecerahan layar
- **ctypes / winsound**: fungsi sistem Windows (bangunkan layar, cegah sleep, bunyi)

## Struktur Proyek

```
Brightness-Control-With-Hand-Detaction/
├── Brighteness.py               # Program utama
├── hand_landmarker.task         # Model MediaPipe untuk deteksi tangan
├── requirements.txt             # Daftar dependensi Python
├── jalankan.bat                 # Jalankan dengan jendela kamera
├── jalankan_tanpa_jendela.bat   # Jalankan di background
├── hentikan.bat                 # Hentikan program background
├── pasang_autostart.bat         # Jalan otomatis saat login Windows
├── hapus_autostart.bat          # Hapus autostart
└── kalibrasi.json               # (otomatis dibuat setelah kalibrasi)
```

## Instalasi

### Prasyarat

- Windows 10 / 11
- Python **3.9 – 3.12**
- Webcam yang berfungsi
- Layar yang mendukung kontrol kecerahan lewat software (umumnya layar laptop)

### Langkah-langkah

1. **Clone repositori**

   ```bash
   git clone https://github.com/cutwynona/Brightness-Control-With-Hand-Detection.git
   cd Brightness-Control-With-Hand-Detaction
   ```

2. **(Opsional) Buat virtual environment**

   Skrip `.bat` otomatis memakai `.venv` jika ada.

   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. **Pasang dependensi**

   ```bash
   pip install -r requirements.txt
   ```

4. **Pastikan** file `hand_landmarker.task` berada di folder yang sama dengan `Brighteness.py`.

## ▶ Cara Menjalankan

### Dengan jendela kamera

Klik dua kali `jalankan.bat`, atau lewat terminal:

```bash
python Brighteness.py
```

### Tanpa jendela (background)

Klik dua kali `jalankan_tanpa_jendela.bat`. Untuk menghentikannya, jalankan `hentikan.bat`.

### Jalan otomatis saat Windows menyala

- Pasang: `pasang_autostart.bat`
- Hapus: `hapus_autostart.bat`

### Argumen baris perintah

| Argumen | Fungsi |
|---|---|
| `--indeks-kamera N` | Pilih kamera ke-N (default `0`) |
| `--tanpa-jendela` | Jalan di background tanpa menampilkan kamera |
| `--mulai-aktif` | Langsung mode `AKTIF` (default: `STANDBY`) |
| `--kalibrasi` | Mulai dengan proses kalibrasi |

Contoh:

```bash
python Brighteness.py --indeks-kamera 1 --mulai-aktif
```

### Tombol keyboard (saat jendela tampil)

| Tombol | Fungsi |
|:---:|---|
| `C` | Mulai kalibrasi |
| `Q` / `ESC` | Keluar |

## Kalibrasi

Panjang cubitan tiap orang berbeda. Kalibrasi membuat 0% dan 100% kecerahan sesuai rentang tangan Anda.

1. Tekan **`C`** (atau jalankan dengan `--kalibrasi`).
2. Ikuti instruksi di layar:
   - **Rapatkan** ibu jari dan telunjuk, lalu tahan.
   - **Renggangkan** ibu jari dan telunjuk selebar mungkin, lalu tahan.
3. Hasil disimpan otomatis ke `kalibrasi.json` dan dipakai pada saat program dijalankan berikutnya.

> Jika kalibrasi gagal (selisih rentang terlalu kecil), program kembali memakai nilai sebelumnya. Tekan `C` untuk mengulang.

## Konfigurasi

Parameter dapat diubah langsung di bagian **KONFIGURASI** pada `Brighteness.py`:

| Parameter | Default | Keterangan |
|---|:---:|---|
| `INDEKS_KAMERA` | `0` | Indeks kamera yang dipakai |
| `FPS_AKTIF` | `0` | Batas FPS mode aktif (`0` = secepat mungkin) |
| `FPS_TERKUNCI` | `10` | Batas FPS saat terkunci |
| `FPS_STANDBY` | `5` | Batas FPS saat standby |
| `DURASI_BANGUN` | `1.0` | Detik menahan telapak untuk membangunkan |
| `DURASI_KUNCI` | `1.5` | Detik menahan kepalan untuk mengunci |
| `WAKTU_HILANG` | `10.0` | Detik tanpa tangan sebelum masuk standby |
| `MATIKAN_LAYAR_SAAT_STANDBY` | `False` | Matikan layar saat masuk standby |
| `LANGKAH_MIN` | `2` | Perubahan minimum (%) sebelum dikirim ke sistem |
| `TOLERANSI_PICKUP` | `10.0` | Toleransi pencocokan jari dengan nilai saat ini (%) |
| `EURO_MIN_CUTOFF` / `EURO_BETA` | `1.0` / `0.05` | Parameter filter penghalus One Euro |
| `BUNYI_FEEDBACK` | `True` | Aktifkan bunyi bip saat mode berubah |

## Cara Kerja Singkat

1. **Tangkap frame** dari webcam, lalu dibalik (mirror) agar gerakan terasa natural.
2. **MediaPipe Hand Landmarker** mendeteksi 21 titik landmark pada tiap tangan (maksimal 2 tangan).
3. **Ekstraksi fitur**
   - *Rasio cubitan* = jarak ujung ibu jari ke ujung telunjuk ÷ jarak pergelangan ke pangkal jari tengah.
   - *Telapak terbuka* = keempat jari lebih jauh dari pergelangan dibanding sendi PIP-nya.
   - *Kepalan* = semua ujung jari lebih dekat ke pergelangan dibanding pangkal jarinya.
4. **Mesin keadaan** memutuskan mode berdasarkan gestur yang ditahan beberapa detik.
5. **Pemetaan** rasio ke persentase 0–100% memakai data kalibrasi, dihaluskan **One Euro Filter**, lalu dikirim ke sistem lewat thread terpisah agar program tidak tersendat.

Jika ada dua tangan di frame, tangan yang **paling besar** (paling dekat kamera) dipakai sebagai pengontrol.

## Pemecahan Masalah

| Masalah | Solusi |
|---|---|
| `Kamera tidak dapat dibuka` | Tutup aplikasi lain yang memakai kamera, atau coba `--indeks-kamera 1`. |
| `File hand_landmarker.task tidak ditemukan` | Letakkan file model di folder yang sama dengan `Brighteness.py`. |
| `Modul screen_brightness_control belum terpasang` | Jalankan `pip install -r requirements.txt`. |
| Kecerahan tidak berubah | Monitor eksternal tertentu tidak mendukung kontrol software (DDC/CI). Coba pada layar laptop. |
| Gestur sulit terdeteksi | Pastikan pencahayaan cukup dan seluruh telapak tangan terlihat jelas di kamera. |
| Layar meloncat / tidak merespons | Cocokkan jari dengan bar kecerahan (garis merah) terlebih dulu karena mode pickup aktif. |
| Program background masih jalan | Jalankan `hentikan.bat`. |

## Anggota Kelompok

| No | Nama | NPM |
|:---:|---|:---:|
| 1 | **Arsha Alifa Mahmud** | 2408107010095 |
| 2 | **Cut Wynona Andromeda** | 2408107010097 |
| 3 | **Nayla Khansa Livya** | 2408107010098 |
