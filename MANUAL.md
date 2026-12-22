# Panduan Pengguna dan Administrator EELP

Rilis 1.2. Dokumen ini menjelaskan cara menggunakan, menerapkan, dan mengoperasikan **EELP**, aplikasi siklus hidup karyawan pada Microsoft 365. Seluruh data contoh dalam repositori bersifat sintetis, dan tidak ada kredensial yang disimpan.

## 1. Aturan bahasa

Dokumen ini memakai satu aturan pelokalan:

- **Label antarmuka dan nilai status ditulis dalam bahasa Inggris, persis seperti yang tampil di layar atau tersimpan di sistem**, dan dicetak tebal. Contoh: pilih **Submit request**; permohonan berstatus **Approved**. Dengan demikian, pengguna dapat mencocokkan petunjuk dengan layar tanpa menebak terjemahan.
- **Penjelasan ditulis dalam bahasa Indonesia baku** dengan sapaan "Anda".
- Nama produk dan objek platform tidak diterjemahkan: Power Apps, Power Automate, SharePoint, Dataverse, Microsoft Approvals, flow, run, list, library, view, environment, environment variable, mailbox, permission level, ledger, recycle bin, rollback, dan offboarding. Nama list dan kolom ditulis biasa, tanpa cetak tebal.
- Istilah yang khusus untuk EELP dijelaskan dalam glosarium (bagian 12).

## 2. Ringkasan solusi

EELP adalah aplikasi kanvas Power Apps yang dapat dibuka di ponsel, tablet, dan desktop. Data disimpan di SharePoint Online secara bawaan; Dataverse tersedia sebagai alternatif. Proses persetujuan dijalankan oleh flow Power Automate melalui Microsoft Approvals, sehingga setiap keputusan tercatat di satu tempat.

| Modul | Fungsi | Layar |
|---|---|---|
| Employee Onboarding | Permohonan karyawan baru serta tugas onboarding untuk IT, Human Resources, Facilities, dan atasan | Onboarding |
| Leave Management | Permohonan cuti, saldo cuti, dan pembatalan dengan pengembalian saldo | New leave request, My requests |
| Expense Claim | Klaim biaya dengan bukti pembayaran, persetujuan atasan, dan persetujuan Finance di atas ambang batas | Expense claim, My requests |
| Asset Management | Aset yang dipinjamkan kepada Anda; penyerahan dan pengembalian oleh EELP Administrators | Assets |
| Visitor Management | Pendaftaran tamu, konfirmasi tuan rumah, serta pencatatan kedatangan dan kepulangan | Visitors |
| Document Approval | Pengajuan dokumen ke folder departemen dan persetujuan sesuai Approval Matrix | Documents |
| Overview | My workload untuk semua pengguna; Operations overview untuk Human Resources, Finance, dan EELP Administrators | Home, Operations overview |

## 3. Peran dan hak akses

Hak akses ditentukan oleh grup SharePoint, bukan oleh aplikasi. Aplikasi hanya menyembunyikan layar yang tidak relevan bagi Anda.

| Grup | Anggota | Yang dapat dilakukan |
|---|---|---|
| EELP Employees | Seluruh karyawan pengguna aplikasi | Membuat permohonan dan melihat permohonan milik sendiri |
| EELP Managers | Atasan langsung | Mengajukan permohonan karyawan baru dan menerima tugas persetujuan |
| EELP HR | Human Resources | Mengelola onboarding, saldo cuti, tamu, dan dokumen |
| EELP Finance | Finance | Meninjau klaim bernilai tinggi dan mencatat pembayaran |
| EELP Administrators | Administrator platform dan akun layanan flow | Memelihara konfigurasi dan menindaklanjuti item berstatus **Error** |

Setelah dibuat, permohonan tidak dapat Anda ubah secara langsung. Pengiriman dan pembatalan dilakukan melalui tombol di aplikasi, yang meneruskannya ke flow EELP Request Action untuk diperiksa. Human Resources dan Finance memegang permission level EELP Records Manager pada list yang berisi data karyawan, sehingga dapat membaca semua item di list tersebut. Rincian per list, termasuk izin per item dan izin folder departemen, tersedia di `docs/security-model.md`. Keanggotaan grup EELP HR, EELP Finance, EELP Managers, dan EELP Administrators harus berupa akun pengguna langsung, bukan grup yang disisipkan.

## 4. Siklus status

Semua modul memakai nilai status yang sama.

| Status | Arti |
|---|---|
| **Draft** | Tersimpan, tetapi belum dikirim untuk diputuskan. Lampiran ditambahkan pada tahap ini. |
| **Submitted** | Sudah dikirim dan sedang menunggu keputusan. |
| **Approved** | Disetujui. Proses lanjutan, misalnya pemotongan saldo atau pembayaran, berjalan otomatis. |
| **Rejected** | Tidak disetujui. Alasannya tercantum pada kolom Decision Comment (cuti dan klaim), Approval Comment (onboarding dan dokumen), atau Audit Note. |
| **Completed** | Seluruh pekerjaan lanjutan selesai, misalnya semua tugas onboarding. |
| **Cancelled** | Dibatalkan oleh pemohon atau oleh Human Resources. |
| **Error** | Pemrosesan otomatis berhenti. Kolom Audit Note menjelaskan penyebabnya, dan EELP Administrators menindaklanjutinya. |

Beberapa modul memiliki status tambahan: **Paid** untuk klaim yang sudah dibayar; **Expected**, **Checked In**, dan **Checked Out** untuk tamu; serta **Posted** untuk transaksi saldo cuti yang sudah dibukukan.

## 5. Panduan pengguna

### 5.1 Home

Layar **Home** menampilkan My workload: permohonan Anda yang sedang diproses, keputusan yang menunggu Anda, tugas onboarding, dan tamu Anda hari ini. Bagian **Common tasks** berisi tombol untuk pekerjaan yang paling sering dilakukan, misalnya **Request leave** dan **Submit an expense claim**. Pilih **Refresh** untuk memuat ulang data.

Jika atasan Anda belum tercatat di direktori perusahaan, layar **Home** menampilkan pesan yang menyebutkan alamat email Human Resources. Selama atasan belum tercatat, permohonan yang memerlukan persetujuan tidak dapat dikirim.

Saat dibuka, EELP membaca keanggotaan grup Anda melalui flow EELP Get User Context. Jika keanggotaan tersebut tidak dapat dipastikan, layar **Home** menampilkan pesan, dan layar untuk atasan, Human Resources, Finance, serta administrator disembunyikan. Pilih **Refresh** untuk mencoba lagi. Jika pesan tetap muncul, hubungi grup EELP Administrators.

### 5.2 New leave request

1. Buka **New leave request**.
2. Pilih jenis cuti, tanggal mulai, dan tanggal selesai. Aplikasi menghitung hari kerja (Senin sampai Jumat) dan saldo yang tersedia setelah dikurangi permohonan Anda yang masih berstatus **Submitted**.
3. Periksa kolom **Approver (your manager in the company directory)**. Nilainya diambil dari direktori perusahaan dan tidak dapat diubah.
4. Jika perlu, lampirkan satu dokumen pendukung berformat PDF, JPG, atau PNG.
5. Pilih **Submit request**.

Aplikasi menolak permohonan dengan tanggal di masa lalu, tanggal selesai sebelum tanggal mulai, periode yang bertumpang tindih, atau saldo yang tidak mencukupi. Jika lampiran ditolak, permohonan tidak dikirim dan draf yang baru tersimpan dibatalkan otomatis; isian formulir tidak hilang, jadi pilih berkas lain lalu kirim ulang. Jika pengiriman gagal setelah permohonan tersimpan, permohonan tetap berstatus **Draft**, isian formulir tidak hilang, dan permohonan tersebut tampil di **My requests** dengan tombol **Submit draft**.

Atasan Anda menerima permintaan persetujuan di Outlook dan di aplikasi Approvals pada Microsoft Teams. Jika belum ada keputusan dalam tiga hari, atasan menerima pengingat. Jika tujuh hari berlalu tanpa keputusan, permohonan dialihkan kepada atasan dari atasan Anda. Setelah permohonan disetujui, saldo dipotong satu kali melalui ledger Leave Balance Transactions.

### 5.3 Expense claim

1. Buka **Expense claim**.
2. Isi kategori, jumlah, mata uang, tanggal, dan justifikasi bisnis minimal 10 karakter.
3. Lampirkan bukti pembayaran. Setelah Anda memilih mata uang, layar menampilkan batas jumlah yang mewajibkan bukti pembayaran.
4. Pilih **Submit claim**.

Jumlah ditampilkan dengan kode mata uang ISO, misalnya `245.50 USD` atau `1,250,000 IDR`; IDR ditampilkan tanpa desimal. Mata uang tidak dikonversi, dan setiap mata uang memiliki ambang batasnya sendiri. Klaim di atas ambang batas Finance disetujui dua kali: pertama oleh atasan, kemudian oleh Finance. Selama tahap kedua, **My requests** menampilkan keterangan **(Finance Review)** di samping status.

### 5.4 My requests

Layar **My requests** menampilkan cuti, klaim, dan dokumen Anda beserta status, komentar keputusan (Decision Comment untuk cuti dan klaim, Approval Comment untuk dokumen), dan Audit Note. Gunakan **Submit draft** untuk mengirim cuti atau klaim berstatus **Draft** tanpa mengetik ulang, misalnya setelah pengiriman sebelumnya gagal. Gunakan **Cancel request** untuk membatalkan cuti yang masih berstatus **Draft** atau **Submitted**, atau cuti berstatus **Approved** yang belum dimulai; saldo dikembalikan otomatis dalam beberapa menit. Gunakan **Cancel claim** untuk klaim yang masih berstatus **Draft** atau **Submitted**.

### 5.5 Approvals

Layar **Approvals** menampilkan tugas persetujuan yang ditujukan kepada Anda, lengkap dengan modul, nomor permohonan, tahap, dan tanggal eskalasi. Keputusan tidak dicatat di aplikasi, tetapi di Microsoft Approvals: melalui pesan Outlook, aplikasi Approvals di Microsoft Teams, atau Power Automate yang dibuka dengan **Open Approvals**. Dengan cara ini, seluruh jejak persetujuan berada di satu tempat. Jika permintaan persetujuan sudah dialihkan karena melewati tujuh hari, Anda menerima pemberitahuan dan tanggapan atas permintaan lama tersebut tidak lagi diterapkan.

### 5.6 Onboarding

Atasan mengisi permohonan karyawan baru di layar **Onboarding**: nama, jabatan, departemen, dan tanggal mulai, paling cepat lima hari setelah tanggal pengajuan. Departemen wajib dipilih; tidak ada nilai bawaan. Permohonan disimpan sebagai **Draft**, lalu dikirim melalui flow EELP Request Action, dan disetujui oleh atasan Anda di direktori. Di bagian **My new hire requests**, gunakan **Submit draft** untuk mengirim draf yang belum terkirim dan **Cancel request** untuk membatalkan permohonan berstatus **Draft** atau **Submitted**. Dokumen onboarding, misalnya kontrak kerja, dikirim di layar **Documents**. Setelah disetujui, flow membuat lima tugas: dua untuk IT (akses sistem dan perangkat kerja), satu untuk Human Resources (kontrak dan penggajian), satu untuk Facilities (ruang kerja dan akses gedung), dan satu untuk Anda sebagai atasan (rencana orientasi). Perbarui status tugas Anda dengan memilih status, lalu pilih **Save status**. Permohonan berstatus **Completed** setelah semua tugas selesai.

### 5.7 Assets

Layar **Assets** menampilkan aset yang dipinjamkan kepada Anda. EELP Administrators mencatat penyerahan dengan **Record assignment**, pengembalian dengan **Record return** beserta catatan kondisi, dan kehilangan dengan **Report lost**. Status aset di daftar aset (asset register) diperbarui otomatis oleh flow.

### 5.8 Visitors

Isi data tamu, pilih tuan rumah dari direktori, dan pastikan tamu telah menerima pemberitahuan privasi. Pilih **Register visitor**. Jika Anda sendiri tuan rumahnya, kunjungan otomatis berstatus **Expected**. Jika Anda mendaftarkan tamu untuk orang lain, tuan rumah diminta mengonfirmasi kunjungan. Petugas resepsionis dari EELP HR atau EELP Administrators mencatat kedatangan beserta nomor kartu tamu melalui **Record arrival**, dan kepulangan melalui **Record departure**. Gunakan **Cancel visit** untuk membatalkan kunjungan yang Anda daftarkan selama masih berstatus **Submitted** atau **Expected**. Data pribadi tamu disamarkan otomatis 30 hari setelah kunjungan.

### 5.9 Documents

Isi judul, jenis dokumen, departemen, versi, dan tanggal kedaluwarsa bila ada, lalu lampirkan berkas PDF, DOCX, XLSX, atau PPTX. Pemberi persetujuan diambil dari Approval Matrix dan tidak dapat diubah. Pilih **Submit for approval**. Berkas disimpan di folder departemen pada library Onboarding Documents, dan pemberi persetujuan mendapat akses baca ke berkas tersebut. Berkas kontrak hanya dapat dibuka oleh EELP HR, EELP Administrators, dan pemberi persetujuannya. Anda tidak dapat menyetujui dokumen Anda sendiri.

### 5.10 Operations overview dan Administration

Layar **Operations overview** hanya tampil bagi anggota EELP HR, EELP Finance, dan EELP Administrators. Layar ini menampilkan angka operasional, misalnya jumlah permohonan yang menunggu keputusan, yang diperbarui flow setiap 30 menit. Layar **Administration** hanya tampil bagi EELP Administrators dan menampilkan sumber data, rilis, waktu pemuatan terakhir, status konteks pengguna, atasan di direktori, keanggotaan grup, dan pesan galat terakhir.

## 6. Penerapan

Penerapan dilakukan oleh EELP Administrators yang juga memiliki izin Site Owner (pemilik situs). Prasyaratnya adalah PowerShell 7, modul `PnP.PowerShell`, dan app registration di Microsoft Entra ID dengan izin delegasi SharePoint. Tidak ada client secret yang digunakan; autentikasi dilakukan secara interaktif. Templat dan skrip memakai nama permission level berbahasa Inggris, sehingga situs harus berbahasa Inggris.

1. Jalankan validator: `python3 tests/validate.py`. Hasilnya harus `PASSED`.
2. Pada situs yang masih memakai rilis 1.0, jalankan `./scripts/Update-EELPRelease.ps1 -SiteUrl <url> -ClientId <id> -DryRun`, periksa rencananya, lalu jalankan kembali tanpa `-DryRun`. Skrip ini mencadangkan data ke CSV, mengubah tipe kolom, mengganti nilai status lama, menandai keputusan lama, dan menyesuaikan view.
3. Jalankan `./scripts/Deploy-EELP.ps1` dengan parameter yang sama; jalankan terlebih dahulu dengan `-DryRun`, lalu tanpa `-DryRun`. Setiap rilis wajib lolos pemeriksaan skema PnP sebelum diterapkan: `Read-PnPSiteTemplate -Path ./template/eelp.pnp.xml` harus memuat templat tanpa galat. `Deploy-EELP.ps1` menjalankan pemeriksaan ini sendiri dan berhenti bila templat ditolak.
4. Jalankan `./scripts/Set-EELPSecurity.ps1` untuk membuat grup, permission level, izin list, dan izin folder. Skrip ini aman dijalankan berulang kali dan diakhiri dengan pemeriksaan kepatuhan. Akun site collection administrator yang tetap memiliki akses pada folder departemen dicantumkan dalam hasil skrip dan perlu diperiksa pada tinjauan hak akses.
5. Bila diperlukan, impor data contoh dengan `./scripts/Import-SampleData.ps1`.
6. Impor flow dari folder `flow/` sesuai `docs/flow-deployment-guide.md`: buat connection reference, isi environment variable, lalu aktifkan flow.
7. Bangun aplikasi di Power Apps Studio berdasarkan `app/app-spec-sharepoint.md`, lalu jalankan daftar periksa `docs/visual-qa-checklist.md` sebelum publikasi.

## 7. Sumber data

SharePoint adalah sumber data bawaan karena sudah termasuk dalam lisensi Microsoft 365. Dataverse dipilih bila diperlukan integritas relasional, keamanan tingkat baris (row-level security) dalam skala besar, atau volume data yang besar.

| Pilihan | Spesifikasi aplikasi | Konsekuensi lisensi |
|---|---|---|
| SharePoint saja | `app/app-spec-sharepoint.md` | Konektor standar; tidak memerlukan lisensi premium |
| Dataverse saja | `app/app-spec-dataverse.md` | Setiap pengguna memerlukan lisensi Power Apps Premium atau lisensi per aplikasi |
| Keduanya dengan variabel `varDataSource` | `app/app-spec.md` | Aplikasi tetap tergolong aplikasi premium meskipun sumber data yang aktif adalah SharePoint |

Status: Dataverse variant: experimental, excluded from release claims until a runtime smoke test passes. Varian Dataverse bersifat eksperimental dan tidak termasuk dalam klaim rilis sampai uji smoke saat runtime berhasil (`docs/flow-deployment-guide.md` bagian 11). Gunakan SharePoint untuk operasional.

Peralihan ke Dataverse dijelaskan di `dataverse/migration-guide.md`: impor solusi `EELPCore`, migrasikan data, aktifkan flow dari `flow/dataverse/`, lalu gunakan spesifikasi Dataverse. Nama flow sama pada kedua varian, sehingga pemanggilan dari aplikasi tidak berubah.

## 8. Operasional

### 8.1 Menangani flow yang gagal

Jika sebuah flow gagal, item terkait berstatus **Error**, kolom Audit Note mencatat Correlation ID, dan EELP Administrators menerima email berisi nama run beserta detail diagnostik.

1. Buka riwayat run flow yang disebut dalam email, lalu cari aksi yang gagal di dalam `Scope_Main`.
2. Perbaiki penyebabnya, misalnya koneksi yang kedaluwarsa, environment variable yang salah, atau atasan yang belum tercatat di direktori.
3. Pada item tersebut, kembalikan status ke **Submitted** dan kolom Processing Stage ke **Not Started**. Flow akan berjalan kembali dengan sendirinya.
4. Jangan menyalin atau membuat ulang permohonan. Pemotongan saldo dilindungi oleh Idempotency Key, sehingga menjalankan ulang flow tidak memotong saldo dua kali.

### 8.2 Koreksi saldo cuti melalui ledger

Saldo cuti tidak boleh diubah langsung di list Leave Balances. Saldo hanya boleh diubah oleh flow EELP Leave Balance Posting.

1. Buat item baru di list Leave Balance Transactions dengan Transaction Type **Adjustment**.
2. Isi Request Reference dengan nomor koreksi, misalnya `ADJ-2030-001`, dan isi Idempotency Key dengan `ADJ-2030-001|Adjustment`.
3. Isi Days Change dengan angka positif untuk menambah hak cuti atau angka negatif untuk menguranginya, lalu isi Audit Note dengan alasan dan nama pemberi persetujuan.
4. Biarkan Transaction Status berisi **Submitted**. Flow membukukan koreksi, mengubah Entitled Days dan Remaining Days, lalu mengubah status menjadi **Posted**. Koreksi negatif yang membuat sisa saldo kurang dari nol ditolak dengan status **Rejected**, dan alasannya dicatat di Audit Note.

### 8.3 Tinjauan hak akses

Lakukan setiap kuartal.

1. Ekspor anggota EELP HR, EELP Finance, EELP Managers, dan EELP Administrators, lalu mintakan konfirmasi kepada pemilik data masing-masing.
2. Jalankan `./scripts/Set-EELPSecurity.ps1 -SiteUrl <url> -ClientId <id>`. Bagian `Verification` pada keluaran skrip mencantumkan setiap perbedaan dengan rencana di `docs/security-model.md`.
3. Pastikan tidak ada pengguna perorangan yang mendapat izin langsung pada list, kecuali izin per item yang diberikan flow.

### 8.4 Offboarding karyawan

1. Human Resources memeriksa aset aktif karyawan di layar **Assets**; EELP Administrators mencatat pengembalian dengan **Record return**.
2. Tugas persetujuan yang masih terbuka untuk karyawan tersebut dialihkan otomatis setelah tujuh hari. Untuk mempercepatnya, perbarui atasan di Microsoft Entra ID, lalu minta pemohon membatalkan dan mengajukan ulang permohonannya.
3. Keluarkan karyawan dari grup EELP. Izin per item pada Approval Queue dan Asset Assignments tidak lagi berlaku setelah akun dinonaktifkan.
4. Saldo cuti dan riwayat transaksi tetap disimpan sesuai kebijakan retensi Human Resources; jangan menghapusnya.

### 8.5 Pencadangan dan pemulihan

- SharePoint menyimpan riwayat versi (hingga 50 versi per item) dan recycle bin selama 93 hari. Item yang terhapus dipulihkan dari recycle bin situs.
- Sebelum setiap rilis, `Update-EELPRelease.ps1` mencadangkan seluruh item ke CSV di folder `-BackupPath`. Simpan folder tersebut di lokasi yang aman sesuai kebijakan perusahaan.
- Untuk Dataverse, buat cadangan environment di Power Platform admin center sebelum mengimpor solusi.
- Saldo cuti dapat direkonstruksi dari ledger Leave Balance Transactions: jumlahkan Days Change per karyawan, jenis cuti, dan tahun untuk transaksi berstatus **Posted**.

### 8.6 Rollback rilis

1. Nonaktifkan flow dari rilis baru.
2. Pulihkan item dari cadangan CSV bila perlu, dengan bantuan EELP Administrators.
3. Dengan `Deploy-EELP.ps1`, terapkan kembali templat rilis sebelumnya dari tag Git yang sesuai.
4. Publikasikan kembali versi aplikasi sebelumnya dari riwayat versi di Power Apps.
5. Untuk Dataverse, impor kembali versi solusi sebelumnya atau pulihkan cadangan environment.

Kolom yang ditambahkan rilis 1.2 tidak perlu dihapus saat rollback dilakukan; rilis 1.0 tidak menggunakannya.

### 8.7 Kepemilikan dukungan

| Area | Pemilik | Pendukung | Waktu tanggap yang disarankan |
|---|---|---|---|
| Item berstatus **Error** dan flow yang gagal | EELP Administrators | Pemilik modul | 1 hari kerja |
| Saldo cuti dan Approval Matrix | EELP HR | EELP Administrators | 2 hari kerja |
| Klaim biaya dan pembayaran | EELP Finance | EELP Administrators | 2 hari kerja |
| Atasan di direktori | Tim identitas IT | EELP HR | 1 hari kerja |
| Hak akses dan grup | EELP Administrators | Pemilik data | Tinjauan kuartalan |
| Perubahan aplikasi dan rilis | Pemilik produk EELP | EELP Administrators | Sesuai jadwal rilis |

## 9. Penanganan masalah

| Gejala | Langkah |
|---|---|
| Pesan "EELP could not load your data" | Pilih **Refresh**. Bila pesan muncul kembali, EELP Administrators memeriksa pesan galat di layar **Administration**. |
| Pesan bahwa atasan tidak tercatat di direktori | Hubungi Human Resources di alamat email yang tertera di pesan agar atasan Anda dicatat di Microsoft Entra ID. |
| Lampiran ditolak | Gunakan PDF, JPG, atau PNG dengan ukuran sesuai batas di layar, lalu kirim ulang. Isian formulir tetap ada; draf yang gagal dibatalkan otomatis. |
| Permohonan berstatus **Error** dengan catatan "Manager mismatch" | Atasan yang tercatat berbeda dengan direktori. Perbarui direktori, lalu ajukan ulang permohonan. |
| Layar **Approvals** tidak menampilkan tugas | Pilih **Refresh**. Tugas muncul setelah flow memprosesnya, biasanya dalam beberapa menit. |
| Saldo belum berubah setelah persetujuan | Periksa ledger Leave Balance Transactions. Status **Submitted** berarti pembukuan belum berjalan; status **Rejected** atau **Error** dijelaskan di Audit Note. |

## 10. Batasan

- Solusi telah divalidasi secara otomatis, termasuk simulasi seluruh skenario flow, tetapi rilis 1.2 belum diimpor ke Power Apps Studio dan Power Automate, dan skrip PowerShell belum dijalankan pada tenant nyata. Hasil yang masih memerlukan bukti langsung tercantum di `docs/qa-report.md`.
- Aplikasi disediakan sebagai spesifikasi untuk dibangun di Power Apps Studio, bukan sebagai berkas `.msapp`.
- Hari kerja tidak memperhitungkan hari libur nasional, dan mata uang tidak dikonversi.
- Ikon di `app/media/` adalah padanan buatan EELP dengan gaya Fluent, bukan aset resmi Microsoft. Cara menggantinya dijelaskan di `app/media/NOTICE.md`.

## 11. Kontak

Pertanyaan penggunaan diajukan kepada Human Resources melalui mailbox yang ditetapkan di environment variable `eelp_HumanResourcesMailbox`. Gangguan teknis diajukan kepada EELP Administrators.

## 12. Glosarium

| Istilah | Penjelasan |
|---|---|
| **EELP** | Aplikasi kanvas Power Apps untuk seluruh karyawan. |
| **flow** | Otomatisasi Power Automate yang menjalankan persetujuan, pembukuan saldo, dan pemeliharaan. |
| **run** | Satu kali eksekusi sebuah flow; riwayatnya dapat dibuka di Power Automate. |
| **list** | Tabel data di SharePoint, misalnya Leave Requests. |
| **library** | Tempat penyimpanan berkas di SharePoint, misalnya Onboarding Documents. |
| **view** | Tampilan tersimpan sebuah list dengan filter dan urutan tertentu, misalnya Awaiting Decision. |
| **Microsoft Approvals** | Layanan persetujuan Microsoft 365 yang dipakai di Outlook, Teams, dan Power Automate. |
| **Approval Queue** | List berisi tugas persetujuan; setiap tugas hanya dapat dibaca oleh pemberi persetujuannya. |
| **Approval Matrix** | List yang menentukan pemberi persetujuan dokumen per jenis dokumen dan departemen. |
| **ledger** | Buku besar transaksi saldo cuti, yaitu list Leave Balance Transactions. Setiap pemotongan, pengembalian, dan koreksi dicatat di sini sebelum saldo diubah. |
| **pembukuan** | Penerapan satu transaksi ledger ke saldo cuti oleh flow EELP Leave Balance Posting. |
| **Idempotency Key** | Kunci unik berupa nomor permohonan dan jenis transaksi, misalnya `LV-20300304-081500-4821|Deduction`, yang mencegah pemotongan ganda. |
| **Processing Stage** | Kolom yang mencatat tahap kerja flow: **Not Started**, **In Review**, **Escalated**, **Finance Review**, **Finalized**, atau **Closed**. |
| **Audit Note** | Catatan otomatis tentang keputusan, eskalasi, dan penyebab status **Error**. |
| **Correlation ID** | Nama run flow yang memproses sebuah item, untuk menelusuri riwayat run. |
| **My workload** | Ringkasan pribadi di layar Home bagi setiap pengguna. |
| **Operations overview** | Layar yang menampilkan angka operasional bagi EELP HR, EELP Finance, dan EELP Administrators. |
| **EELP Records Manager** | Permission level yang memungkinkan Human Resources atau Finance membaca semua item pada list yang berisi data karyawan, sesuai `docs/security-model.md`. |
| **environment variable** | Nilai konfigurasi per environment Power Platform, misalnya mailbox Human Resources atau ambang batas klaim. |
| **connection reference** | Penghubung antara flow dan koneksi akun layanan di dalam solusi. |

## 13. Pernyataan bantuan AI

Repositori ini disusun dengan bantuan AI (Kiro) di bawah arahan pemilik repositori, yang bertanggung jawab atas peninjauan dan penerimaan hasil. Seluruh data bersifat sintetis. Validasikan setiap artefak di environment non-produksi sebelum digunakan.
