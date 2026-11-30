# Kontrol Kecerahan Layar dengan Gestur Tangan (UAS)

Pengembangan dari `Brighteness.py` (UTS). Tujuan: laptop bisa dikendalikan
**tanpa menyentuh apa pun** (misalnya saat tangan kotor), cukup lewat webcam.

## Cara menjalankan

1. Taruh semua file ini di folder project lama (yang sudah ada `.venv`-nya),
   atau buat folder baru.
2. Pasang library (sekali saja):
   ```
   pip install -r requirements.txt
   ```
3. Jalankan:
   - Klik dua kali `jalankan.bat` (dengan jendela kamera), atau
   - `python kontrol_tangan.py`

Opsi tambahan: `--kalibrasi`, `--mulai-aktif`, `--tanpa-jendela`,
`--indeks-kamera 1`.

## Daftar pengembangan

| # | Pengembangan | Masalah di versi UTS | Solusi |
|---|--------------|----------------------|--------|
| 1 | **Normalisasi ukuran tangan** | Jarak jari diukur dalam piksel, jadi hasilnya berubah kalau tangan dekat/jauh dari kamera | Jarak ibu jari-telunjuk dibagi panjang telapak (pergelangan ke pangkal jari tengah) |
| 2 | **Kalibrasi** | Rentang 15-220 piksel dipatok tetap untuk semua orang | Tekan `C`: rapatkan lalu renggangkan jari, rentang disimpan di `kalibrasi.json` |
| 3 | **One Euro Filter** | Penghalus lama membuat respons lambat atau bergetar | Stabil saat tangan diam, tetap cepat saat tangan bergerak |
| 4 | **Mode STANDBY / AKTIF / TERKUNCI** | Setiap tangan yang lewat langsung mengubah kecerahan | Perubahan hanya terjadi di mode AKTIF |
| 5 | **Gestur bangun layar** | Harus menyentuh laptop untuk menyalakan layar | Telapak terbuka 1 detik membangunkan layar |
| 6 | **Gestur kunci** | Gerakan tidak sengaja ikut mengubah nilai | Kepalan 1,5 detik mengunci, telapak terbuka 1 detik membuka |
| 7 | **Mode pickup** | Saat tangan muncul, nilai bisa loncat tiba-tiba | Jari harus dicocokkan dulu dengan bar sebelum kontrol aktif |
| 8 | **Hemat daya** | Kamera diproses penuh terus-menerus | Saat STANDBY hanya 5 FPS, TERKUNCI 10 FPS |
| 9 | **Cegah laptop Sleep** | Kalau Sleep, kamera dan program mati | `SetThreadExecutionState` mencegah Sleep (layar tetap boleh mati) |
| 10 | **Mode background + autostart** | Harus membuka terminal dan menjalankan manual | `--tanpa-jendela`, `pasang_autostart.bat`, bip sebagai umpan balik |
| 11 | **Pengiriman asinkron** | `set_brightness` yang lambat menahan video | Dikirim lewat thread terpisah |
| 12 | **HUD informasi** | Informasi minim | Mode, bilah progres gestur, FPS, dan bar kecerahan |

## Gestur

| Mode | Gestur | Hasil |
|------|--------|-------|
| STANDBY | Telapak terbuka 1 detik | Layar menyala, masuk AKTIF |
| AKTIF | Cubit/renggangkan ibu jari dan telunjuk | Atur kecerahan |
| AKTIF | Kepalan (semua tangan yang terlihat) 1,5 detik | TERKUNCI |
| AKTIF | Tidak ada tangan 10 detik | STANDBY |
| TERKUNCI | Telapak terbuka 1 detik | Kembali AKTIF |

Jika dua tangan terlihat, yang dipakai mengatur kecerahan adalah tangan yang
paling besar di frame (paling dekat kamera).

**Mode pickup:** setelah AKTIF atau setelah tangan hilang, garis merah di bar
menunjukkan posisi jarimu. Gerakkan jari sampai garis merah mendekati isi bar
(selisih 10%), baru kontrol aktif. Ini mencegah kecerahan meloncat.

## Berjalan tanpa menyentuh laptop

1. Jalankan `pasang_autostart.bat` sekali. Program akan aktif otomatis setiap
   login, tanpa jendela, dalam mode STANDBY.
2. Atur Windows: Settings > System > Power > **Sleep = Never**. "Turn off
   screen" boleh diatur pendek (misal 1 menit).
3. Saat layar gelap, tunjukkan telapak terbuka 1 detik ke kamera. Layar
   menyala dan terdengar bip.
4. Hentikan program dengan `hentikan.bat` (mode tanpa jendela tidak punya
   tombol keluar).

Bip nada tinggi = AKTIF, nada rendah = STANDBY, nada sedang = TERKUNCI.

## Batasan

- **Laptop Sleep/Hibernate/mati**: tidak bisa dibangunkan kamera, karena CPU
  berhenti dan program tidak berjalan. Program ini hanya membangunkan **layar**.
- **Lid ditutup**: webcam bawaan ikut tertutup. Gunakan webcam USB eksternal
  dan atur "When I close the lid" menjadi "Do nothing".
- Kontrol kecerahan lewat `screen_brightness_control` bekerja pada layar
  laptop dan monitor yang mendukung DDC/CI.
- Ambang gestur (telapak, kepalan) bisa perlu disesuaikan dengan kamera dan
  pencahayaan. Di jendela kamera ada teks "Gestur: telapak/kepalan" untuk
  membantu mengecek deteksinya.

## Pengaturan yang bisa diubah

Semuanya ada di bagian `KONFIGURASI` pada `kontrol_tangan.py`:
`DURASI_BANGUN`, `DURASI_KUNCI`, `WAKTU_HILANG`, `FPS_STANDBY`,
`TOLERANSI_PICKUP`, `MATIKAN_LAYAR_SAAT_STANDBY`, `BUNYI_FEEDBACK`, dan
lainnya.

## Struktur kode

- `Mesin`: otak program (mode STANDBY/AKTIF/TERKUNCI/KALIBRASI), tidak
  bergantung pada kamera sehingga mudah diuji.
- `Kendali`: pengendali kecerahan (pickup + filter).
- `OneEuro`, `TahanGestur`, `Kalibrasi`: komponen pendukung.
- `rasio_jari`, `telapak_terbuka`, `kepalan`: fungsi geometri tangan.
- `main()`: kamera, MediaPipe, dan tampilan.

## Daftar file

- `kontrol_tangan.py`: program utama
- `hand_landmarker.task`: model MediaPipe (dari project UTS)
- `requirements.txt`: daftar library
- `jalankan.bat`: jalan dengan jendela
- `jalankan_tanpa_jendela.bat`: jalan di background
- `pasang_autostart.bat` / `hapus_autostart.bat`: jalan otomatis saat login
- `hentikan.bat`: hentikan mode background
