# Panduan Pengguna dan Administrator EELP

**Enterprise Employee Lifecycle Platform (EELP)**. Dokumen ini ditulis dalam Bahasa Indonesia baku untuk pengguna dan administrator. Seluruh data dalam repositori ini bersifat sintetis dan tidak ada kredensial yang disimpan.

## 1. Ringkasan

EELP adalah solusi referensi Microsoft 365 untuk siklus hidup karyawan. Solusi ini menggunakan empat layanan: Power Apps, Power Automate, SharePoint Online, dan Dataverse. SharePoint adalah sumber data bawaan. Dataverse adalah pilihan alternatif yang dipilih melalui satu variabel.

| Modul | Fungsi |
|---|---|
| Employee Onboarding | Permohonan karyawan baru, tugas orientasi, dan pustaka dokumen per departemen |
| Leave Management | Pengajuan cuti, saldo cuti, dan persetujuan atasan |
| Asset Management | Daftar aset dan penugasan aset |
| Visitor Management | Daftar tamu yang dijadwalkan |
| Expense Claim | Pengajuan klaim biaya dan persetujuan atasan |
| Document Approval | Persetujuan dokumen |
| Dashboard | Layar Dasbor pada aplikasi Power Apps: kartu ringkasan, persetujuan tertunda, grafik status, dan aktivitas terbaru |

## 2. Prasyarat

- Situs SharePoint Online yang Anda kelola. Contoh dalam dokumen: `https://2s57pg.sharepoint.com/sites/EELP` (nilai contoh).
- PowerShell 7 dan modul `PnP.PowerShell`.
- Registrasi aplikasi Entra ID dengan izin delegasi SharePoint. Anda memerlukan Application (client) ID. Tidak ada rahasia klien yang digunakan.
- Lisensi Power Apps dan Power Automate yang sesuai. Dataverse memerlukan lisensi premium.

## 3. Penerapan (deployment)

1. Jalankan validator: `python3 tests/validate.py`. Hasil harus `PASSED`.
2. Uji coba tanpa perubahan:
   `./scripts/Deploy-EELP.ps1 -SiteUrl https://2s57pg.sharepoint.com/sites/EELP -ClientId <application-client-id> -DryRun`
3. Terapkan templat dengan perintah yang sama tanpa `-DryRun`. Proses masuk bersifat interaktif.
4. Impor data sintetis: `./scripts/Import-SampleData.ps1 -SiteUrl <url> -ClientId <id> -DemoUserEmail <email huruf kecil Anda> -DemoManagerEmail <email atasan huruf kecil> -DryRun`. Hapus `-DryRun` untuk mengimpor.
5. Impor ketiga alur dari folder `flow/` mengikuti `docs/flow-deployment-guide.md`: buat referensi koneksi (SharePoint, Office 365 Outlook, Approvals), atur variabel lingkungan (`eelp_SiteUrl`, nama daftar, kotak surat, `eelp_ApplicationUrl`), aktifkan alur, lalu jalankan 19 kasus uji pada `flow/test-cases.json`.
6. Bangun aplikasi kanvas di Power Apps Studio berdasarkan `app/app-spec.md`, hubungkan daftar SharePoint, lalu publikasikan.

## 4. Sumber Data

Variabel `varDataSource` pada `App.OnStart` adalah satu-satunya sakelar. Nilai bawaan adalah `"SharePoint"`.

**Mengganti ke Dataverse:**

1. Buat tabel Dataverse dan migrasikan data sesuai `dataverse/migration-guide.md`.
2. Tambahkan sumber data Dataverse pada aplikasi (nama tampilan harus sama persis dengan daftar pada `app/app-spec.md`, bagian 3).
3. Ubah pernyataan pertama `App.OnStart` menjadi `Set(varDataSource, "Dataverse");`.
4. Jalankan OnStart dan pastikan layar Home menampilkan `Data source: Dataverse`.
5. Arahkan ulang alur Power Automate ke Dataverse sebelum pengguna mengajukan permohonan.

Yang tidak berubah: seluruh layar, kontrol, navigasi, validasi, dan nama kolom koleksi. Untuk kembali ke SharePoint, ubah nilai variabel menjadi `"SharePoint"`; daftar SharePoint tidak diubah oleh migrasi.

## 5. Panduan pengguna aplikasi

Aplikasi responsif: pada ponsel tersedia bilah navigasi bawah; pada tablet dan desktop tersedia panel navigasi di sisi kiri.

### 5.1 Dasbor

Menampilkan kartu ringkasan modul (onboarding, cuti, aset, tamu, klaim biaya, dokumen), daftar persetujuan tertunda, grafik status cuti dan klaim biaya, serta aktivitas terbaru. Pilih **Refresh data** untuk memuat ulang data dari sumber data.

### 5.2 Home

Menampilkan sapaan, tindakan cepat, saldo cuti tahun berjalan, aset yang ditugaskan, dan tamu yang akan datang.

### 5.3 Pengajuan cuti (New Leave Request)

1. Pilih jenis cuti, tanggal mulai, dan tanggal selesai.
2. Periksa email atasan yang terisi otomatis; ubah bila perlu.
3. Pilih **Submit request**.

Aplikasi memeriksa tanggal, hari kerja, saldo yang tersedia (setelah dikurangi permohonan tertunda), dan tumpang tindih dengan cuti lain. Bila ada pelanggaran, aplikasi menampilkan pesan peringatan dan tidak menyimpan data.

### 5.4 Permohonan saya (My Requests)

Menampilkan riwayat cuti dan klaim biaya beserta status dan komentar atasan. Cuti berstatus Pending dapat dibatalkan dengan **Cancel request**.

### 5.5 Klaim biaya (Expense Claim)

Isi kategori, nominal, mata uang, tanggal, dan justifikasi bisnis (minimal 10 karakter). Klaim tidak boleh bertanggal di masa depan atau lebih dari 90 hari yang lalu, dan klaim ganda dengan kategori, nominal, serta tanggal yang sama ditolak.

### 5.6 Persetujuan atasan (Manager Approvals)

Atasan memilih permohonan, mengisi komentar (wajib saat menolak), lalu memilih **Approve** atau **Reject**. Bila permohonan telah diputuskan oleh pihak lain, aplikasi menampilkan peringatan. Alur Power Automate kemudian mengirim pemberitahuan dan, untuk cuti yang disetujui, mengurangi saldo.

## 6. Alur Power Automate

| Alur | Pemicu | Hasil |
|---|---|---|
| EELP Onboarding Approval | Permohonan karyawan baru berstatus Submitted | Persetujuan atasan, status diperbarui, lima tugas orientasi dibuat, pemberitahuan dikirim |
| EELP Leave Approval | Cuti berstatus Pending (tahap None) atau keputusan Approved/Rejected (tahap belum Finalized) | Pemberitahuan atasan, pengurangan saldo, email keputusan |
| EELP Expense Approval | Klaim berstatus Submitted atau keputusan atasan | Pemberitahuan atasan dan keuangan, email keputusan |

Setiap tindakan SharePoint dan Outlook mencoba ulang hingga empat kali secara eksponensial. Setiap alur memiliki cakupan `Scope_Main` dan `Scope_Catch`. Bila terjadi kegagalan, status item diubah menjadi Error, administrator menerima email, dan alur dihentikan dengan status Failed. Kolom `Flow Stage` mencegah alur berjalan berulang akibat pembaruan oleh alur itu sendiri.

## 7. Penanganan masalah

| Gejala | Tindakan |
|---|---|
| Pesan "The application data could not be loaded" | Periksa koneksi sumber data dan hak akses, lalu pilih Refresh data |
| Daftar kosong | Pastikan email pengguna tersimpan dengan huruf kecil pada kolom terkait |
| Alur tidak berjalan | Periksa koneksi, status alur (On), dan kondisi pemicu |
| Penerapan templat gagal pada FieldRef | Pastikan FieldRef pada daftar memiliki `DisplayName` dan FieldRef pada tipe konten tidak memilikinya |

## 8. Konvensi penamaan

Seluruh kolom khusus SharePoint diawali `Eelp`; kolom Dataverse diawali `eelp_`. Rincian tersedia pada `docs/naming-conventions.md`.

## 9. Batasan

- Solusi telah dibuat dan divalidasi secara statis; belum diimpor ke Power Apps Studio atau Power Automate pada tenant langsung. Rumus dan parameter konektor harus dikonfirmasi saat pembangunan pertama.
- Aplikasi kanvas disediakan sebagai spesifikasi, bukan berkas `.msapp`.
- Hari kerja tidak memperhitungkan hari libur nasional.
- Aksesibilitas: rasio kontras, ukuran target sentuh (44 px pada ponsel), urutan fokus, dan label pembaca layar ditetapkan pada spesifikasi, tetapi belum diuji dengan pembaca layar.
- Ikon Fluent diimpor sebagai berkas SVG dan tidak disertakan dalam repositori.

## 10. Pernyataan bantuan AI

Repositori ini dibuat dengan bantuan AI (Kiro) di bawah arahan pemilik repositori, yang bertanggung jawab atas peninjauan dan penerimaan hasil. Seluruh data bersifat sintetis. Validasi seluruh artefak pada lingkungan non-produksi sebelum digunakan.
