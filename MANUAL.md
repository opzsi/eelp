# Panduan Pengguna dan Administrator EELP

Rilis 1.3. Dokumen ini menjelaskan cara menggunakan, menerapkan, dan mengoperasikan **EELP**, aplikasi siklus hidup karyawan pada Microsoft 365. Seluruh data contoh dalam repositori bersifat sintetis, dan tidak ada kredensial yang disimpan.

Status rilis 1.3: panduan pengguna di bagian 5 menjelaskan aplikasi menurut spesifikasi rilis 1.3 (`app/app-spec-sharepoint.md`, 19 layar). Aplikasi yang sedang berjalan (app ID `bfcd97d9-68e8-4eea-a0e3-43d2a4d5515e`) masih memakai versi rilis 1.2 dengan enam layar: Home, Operations overview, New leave request, My requests, Expense claim, dan Approvals. Layar baru baru tersedia setelah aplikasi dibangun ulang di Power Apps Studio mengikuti `docs/studio-build-checklist.md`.

## 1. Aturan bahasa

Dokumen ini memakai satu aturan pelokalan:

- **Label antarmuka dan nilai status ditulis dalam bahasa Inggris, persis seperti yang tampil di layar atau tersimpan di sistem**, dan dicetak tebal. Contoh: pilih **Submit request**; permohonan berstatus **Approved**. Dengan demikian, pengguna dapat mencocokkan petunjuk dengan layar tanpa menebak terjemahan.
- **Penjelasan ditulis dalam bahasa Indonesia baku** dengan sapaan "Anda".
- Nama produk dan objek platform tidak diterjemahkan: Power Apps, Power Automate, SharePoint, Dataverse, Microsoft Approvals, flow, run, list, library, view, environment, environment variable, mailbox, permission level, Requested Decision, ledger, recycle bin, rollback, dan offboarding. Nama list dan kolom ditulis biasa, tanpa cetak tebal.
- Istilah yang khusus untuk EELP dijelaskan dalam glosarium (bagian 12).

## 2. Ringkasan solusi

EELP adalah aplikasi kanvas Power Apps yang dapat dibuka di ponsel, tablet, dan desktop. Data disimpan di SharePoint Online secara bawaan; Dataverse tersedia sebagai alternatif. Keputusan persetujuan dicatat di aplikasi pada list Approval Queue, lalu diterapkan oleh flow Power Automate, sehingga setiap keputusan tercatat di satu tempat beserta jejak auditnya.

| Modul | Fungsi | Layar |
|---|---|---|
| Employee Onboarding | Permohonan karyawan baru, pipeline per fase, perjalanan onboarding sampai hari ke-90, dan tugas untuk IT, Human Resources, Facilities, dan atasan | Onboarding, New hire request, Onboarding journey |
| Leave Management | Permohonan cuti, saldo cuti, dan pembatalan dengan pengembalian saldo | Leave, New leave request |
| Expense Claim | Klaim biaya dengan bukti pembayaran, persetujuan atasan, dan persetujuan Finance di atas ambang batas | Expenses, Expense claim |
| Asset Management | Aset yang dipinjamkan kepada Anda; daftar aset, riwayat peminjaman, penyerahan dan pengembalian oleh EELP Administrators | Assets, Asset assignment |
| Visitor Management | Konsol tamu hari ini, pendaftaran tamu, konfirmasi tuan rumah, serta pencatatan kedatangan dan kepulangan | Visitors, Visitor registration |
| Document Approval | Daftar dokumen dengan versi dan tanggal kedaluwarsa, pengajuan ke folder departemen, persetujuan sesuai Approval Matrix, dan konfirmasi baca (acknowledgement) | Documents, Document submission |
| Approvals | Kotak masuk persetujuan dari Approval Queue dengan penanda SLA | Approvals |
| Ringkasan | Home sesuai peran, My work untuk semua pekerjaan Anda, Operations overview dengan drill-down, detail rekaman dengan timeline audit | Home, My work, Operations overview, Record detail, Administration |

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

### 5.1 Tata letak aplikasi

Setiap layar memiliki susunan yang sama:

- Header di bagian atas: ikon layar, nama aplikasi, judul layar, tombol **Night mode** atau **Day mode** untuk beralih tema gelap dan terang, serta nama Anda dan peran halaman Home yang aktif.
- Command bar di bawah header: breadcrumb (misalnya Home / Leave / New leave request; pilih **Home** untuk kembali), perintah layar seperti **New leave request**, dan **Refresh** untuk memuat ulang data.
- Navigasi kiri berisi semua modul yang boleh Anda buka, dikelompokkan per bagian. Di ponsel, navigasi berpindah ke bagian bawah layar dengan lima item utama.
- Panel detail kanan pada layar daftar (tablet dan desktop): pilih sebuah baris untuk melihat ringkasannya beserta tindakan berikutnya; pilih **Close panel** untuk menutupnya. Di ponsel, memilih baris langsung membuka detail rekaman.

Setiap layar daftar memakai tabel yang sama: pilih view tersimpan di bagian atas (misalnya **My leave** atau **All leave**), ketik di kotak pencarian, pilih chip filter (setiap chip menampilkan jumlahnya), ubah urutan, lalu pilih **Clear filters** untuk mengembalikan tampilan awal. Status selalu tampil sebagai teks berwarna. Centang beberapa baris untuk menampilkan tindakan massal, misalnya **Mark selected complete**. Bila tidak ada data, tabel menampilkan pesan kosong; selama data dimuat, tampil pesan pemuatan; bila pemuatan gagal, tampil pesan galat.

Pilih **Open** pada sebuah baris untuk membuka detail rekaman. Detail rekaman memiliki empat tab: **Overview** (langkah berikutnya dan fakta utama), **Details** (semua kolom), **Timeline** (pembuatan, tugas persetujuan, keputusan, kedatangan atau penyerahan, dan catatan pemrosesan flow, dari yang terbaru), dan **Related** (tugas persetujuan, tugas onboarding, versi dokumen, atau riwayat peminjaman). Pilih **Back** untuk kembali ke daftar.

### 5.2 Home

Layar **Home** menampilkan My workload sesuai peran Anda, yang dibaca dari keanggotaan grup melalui flow EELP Get User Context:

- **Employee**: permohonan dan tugas yang masih terbuka, sisa cuti tahunan, dokumen yang perlu dikonfirmasi, aset yang Anda pinjam, dan tamu Anda hari ini.
- **Manager**: keputusan yang menunggu Anda dan yang terlambat, karyawan baru Anda yang masih dalam fase preboarding, tugas onboarding Anda, dan tamu yang Anda terima hari ini.
- **Human Resources**: cuti yang menunggu keputusan atau perlu ditindaklanjuti, karyawan baru dalam fase preboarding, tugas onboarding yang terhambat, tamu yang sedang berada di lokasi, dan dokumen yang kedaluwarsa dalam 30 hari.

Jika Anda memiliki lebih dari satu peran, pilih chip peran di bagian atas Home. Pilih **View** pada sebuah angka untuk membuka daftar yang sudah tersaring. Bagian **Common tasks** berisi tombol untuk pekerjaan yang paling sering dilakukan, misalnya **Request leave**, **Claim an expense**, dan **Open my work**.

Jika atasan Anda belum tercatat di direktori perusahaan, layar **Home** menampilkan pesan yang menyebutkan alamat email Human Resources. Selama atasan belum tercatat, permohonan yang memerlukan persetujuan tidak dapat dikirim.

Jika keanggotaan grup Anda tidak dapat dipastikan, layar **Home** menampilkan pesan, dan layar untuk atasan, Human Resources, Finance, serta administrator disembunyikan. Pilih **Refresh** untuk mencoba lagi. Jika pesan tetap muncul, hubungi grup EELP Administrators.

### 5.3 My work

Layar **My work** menggabungkan semua pekerjaan Anda dalam satu daftar: permohonan di setiap modul, tugas onboarding, tugas persetujuan, tamu yang Anda terima, aset yang Anda pinjam, dan dokumen yang perlu dikonfirmasi. View **Open items** hanya menampilkan pekerjaan yang belum selesai. Chip **Overdue** menampilkan tugas dan persetujuan yang melewati tenggat. Pilih **Open** untuk membuka daftar modul yang tersaring pada nomor tersebut.

### 5.4 Leave dan New leave request

Layar **Leave** menampilkan permohonan cuti Anda (view **My leave**) beserta saldo tahun berjalan. EELP HR juga melihat semua permohonan (view **All leave**) dan transaksi saldo yang perlu ditindaklanjuti (view **Balance exceptions**).

1. Pilih **New leave request**.
2. Pilih jenis cuti, tanggal mulai, dan tanggal selesai. Aplikasi menghitung hari kerja (Senin sampai Jumat) dan saldo yang tersedia setelah dikurangi permohonan Anda yang masih berstatus **Submitted**.
3. Periksa kolom **Approver (your manager in the company directory)**. Nilainya diambil dari direktori perusahaan dan tidak dapat diubah.
4. Jika perlu, lampirkan satu dokumen pendukung berformat PDF, JPG, atau PNG.
5. Pilih **Submit request**. Setelah berhasil, layar **Leave** terbuka.

Aplikasi menolak permohonan dengan tanggal di masa lalu, tanggal selesai sebelum tanggal mulai, periode yang bertumpang tindih, atau saldo yang tidak mencukupi. Jika lampiran ditolak, permohonan tidak dikirim dan draf yang baru tersimpan dibatalkan otomatis; isian formulir tidak hilang. Jika pengiriman gagal setelah permohonan tersimpan, permohonan tetap berstatus **Draft** dan tampil di layar **Leave** dengan tombol **Submit draft**. Gunakan **Cancel request** untuk membatalkan cuti berstatus **Draft** atau **Submitted**, atau cuti berstatus **Approved** yang belum dimulai; saldo dikembalikan otomatis dalam beberapa menit.

Atasan Anda menerima email permintaan keputusan dengan tautan ke layar **Approvals** di EELP, lalu memutuskan di sana. Jika belum ada keputusan dalam tiga hari, atasan menerima pengingat. Jika tujuh hari berlalu tanpa keputusan, permohonan dialihkan kepada atasan dari atasan Anda. Setelah disetujui, saldo dipotong satu kali melalui ledger Leave Balance Transactions.

### 5.5 Expenses dan Expense claim

Layar **Expenses** menampilkan klaim Anda (view **My claims**); EELP Finance dan EELP Administrators juga melihat semua klaim (view **All claims**). Chip **Finance review** menampilkan klaim yang sedang ditinjau Finance.

1. Pilih **New expense claim**.
2. Isi kategori, jumlah, mata uang, tanggal, dan justifikasi bisnis minimal 10 karakter.
3. Lampirkan bukti pembayaran. Setelah Anda memilih mata uang, layar menampilkan batas jumlah yang mewajibkan bukti pembayaran.
4. Pilih **Submit claim**.

Jumlah ditampilkan dengan kode mata uang ISO, misalnya `245.50 USD` atau `1,250,000 IDR`; IDR ditampilkan tanpa desimal. Mata uang tidak dikonversi. Klaim di atas ambang batas Finance disetujui dua kali: pertama oleh atasan, kemudian oleh Finance. Gunakan **Submit draft** untuk draf yang belum terkirim dan **Cancel claim** untuk klaim berstatus **Draft** atau **Submitted**.

### 5.6 Approvals

Layar **Approvals** adalah kotak masuk persetujuan dari Approval Queue. Angka di bagian atas menghitung tugas yang menunggu Anda, yang terlambat, yang jatuh tempo hari ini, dan yang jatuh tempo dalam dua hari. Setiap baris menampilkan penanda SLA: **Overdue**, **Due today**, **Due soon**, atau **On track**. Saring dengan chip SLA atau chip modul, lalu buka rekaman untuk melihat timeline persetujuannya. EELP HR dan EELP Administrators juga melihat semua tugas yang masih terbuka dan yang kedaluwarsa.

Keputusan dicatat langsung di layar ini. Pilih sebuah tugas; kartu keputusan menampilkan ringkasan, penanda SLA, kolom komentar keputusan, dan kolom delegasi.

- **Approve**: menyetujui tugas. Komentar bersifat opsional. Tombol **Approve** juga tersedia di setiap baris.
- **Reject**: menolak tugas. Alasan wajib diisi (minimal lima karakter) dan dikirim kepada pemohon.
- **Delegate**: menyerahkan keputusan kepada rekan kerja yang dipilih dari direktori. Anda tidak dapat mendelegasikan kepada diri sendiri atau kepada pemohon. Rekan tersebut menerima email dan tugasnya muncul di layar **Approvals** miliknya.
- Centang beberapa tugas untuk memakai **Approve selected** atau **Reject selected**; penolakan massal memakai satu alasan untuk semua pemohon. Tugas yang sudah diputuskan, sedang diproses, atau bukan milik Anda dilewati, dan notifikasi menyebutkan jumlah yang tercatat, dilewati, dan gagal.

Sebelum mencatat keputusan, aplikasi membaca ulang tugas tersebut. Keputusan hanya dapat dicatat oleh pemberi persetujuan yang ditugaskan, delegasinya, EELP HR, atau EELP Administrators, dan hanya selama tugas masih terbuka dan belum ada keputusan lain yang sedang diproses. Setelah dicatat di kolom Requested Decision, baris menampilkan **Decision pending**. Flow memeriksa kembali siapa yang mencatat keputusan (berdasarkan kolom Editor yang diisi SharePoint) dan menerapkannya paling lambat 15 menit kemudian; pemohon lalu menerima email. Keputusan yang tidak memenuhi aturan ditolak oleh flow, dicatat di Audit Note, dan diberitahukan kepada Anda dan EELP Administrators; tugas tetap terbuka. Jika tujuh hari berlalu tanpa keputusan, tugas berstatus **Expired** dan permohonan dialihkan kepada atasan dari pemberi persetujuan.

### 5.7 Onboarding

Layar **Onboarding** memiliki view **My new hire requests** untuk atasan, **All new hires** untuk EELP HR, serta **My onboarding tasks** dan **All open tasks** untuk tugas. Pipeline di bagian atas menghitung karyawan baru yang disetujui per fase: **Preboarding**, **Day 1**, **Week 1**, **First 30 days**, dan **Days 31 to 90**; pilih sebuah fase untuk menyaringnya.

Atasan mengisi permohonan karyawan baru dengan **New hire request**: nama, jabatan, departemen, dan tanggal mulai, paling cepat lima hari setelah tanggal pengajuan. Permohonan disimpan sebagai **Draft**, dikirim melalui flow EELP Request Action, lalu disetujui oleh atasan Anda di direktori. Setelah disetujui, flow membuat lima tugas: dua untuk IT, satu untuk Human Resources, satu untuk Facilities, dan satu untuk Anda sebagai atasan.

Pilih **Open journey** untuk membuka perjalanan onboarding karyawan tersebut: fase saat ini, kemajuan tugas, tonggak dari preboarding sampai hari ke-90, dan daftar periksa per pemilik (HR, IT, Facilities, Manager). Ubah status tugas Anda, lalu pilih **Save status**. EELP HR dapat mencentang beberapa tugas dan memilih **Mark selected complete**. Permohonan berstatus **Completed** setelah semua tugas selesai.

### 5.8 Assets

Layar **Assets** menampilkan aset yang Anda pinjam (view **My assets**). EELP HR dan EELP Administrators juga melihat daftar aset (view **Asset register**) dan riwayat peminjaman (view **Assignments**). EELP Administrators memilih **Assign asset** atau **Assign** pada aset yang tersedia, lalu **Record assignment**; pengembalian dicatat dengan **Record return** beserta catatan kondisi, dan kehilangan dengan **Report lost**. Status aset diperbarui otomatis oleh flow, dan timeline rekaman aset menampilkan setiap penyerahan dan pengembalian.

### 5.9 Visitors

Layar **Visitors** adalah konsol tamu: angka tamu yang diharapkan hari ini, yang sedang berada di lokasi, yang sudah pulang, dan yang menunggu konfirmasi tuan rumah. View **Today**, **Upcoming**, dan **My registrations** tersedia untuk semua pengguna; resepsionis dari EELP HR dan EELP Administrators juga memakai view **All recent**.

Pilih **Pre-register visitor**, isi data tamu, pilih tuan rumah dari direktori, dan pastikan tamu telah menerima pemberitahuan privasi. Pilih **Register visitor**. Jika Anda sendiri tuan rumahnya, kunjungan otomatis berstatus **Expected**; jika tidak, tuan rumah diminta mengonfirmasi kunjungan. Resepsionis mengisi nomor kartu tamu lalu memilih **Check in**, dan memilih **Check out** saat tamu pulang; beberapa tamu sekaligus dapat dicentang lalu dipulangkan dengan **Check out selected**. Gunakan **Cancel visit** untuk membatalkan kunjungan yang Anda daftarkan selama masih berstatus **Submitted** atau **Expected**. Data pribadi tamu disamarkan otomatis 30 hari setelah kunjungan.

### 5.10 Documents

Layar **Documents** menampilkan dokumen Anda (view **My documents**), semua dokumen untuk EELP HR (view **All documents**), dan kebijakan yang sudah disetujui untuk dikonfirmasi (view **Policies to acknowledge**). Setiap baris menampilkan versi, status kedaluwarsa (**Valid**, **Expiring** dalam 30 hari, atau **Expired**), dan status konfirmasi Anda.

Pilih **Submit document**, isi judul, jenis dokumen, departemen, versi, dan tanggal kedaluwarsa bila ada, lalu lampirkan berkas PDF, DOCX, XLSX, atau PPTX. Pemberi persetujuan diambil dari Approval Matrix dan tidak dapat diubah. Pilih **Submit for approval**. Berkas kontrak hanya dapat dibuka oleh EELP HR, EELP Administrators, dan pemberi persetujuannya; Anda tidak dapat menyetujui dokumen Anda sendiri. Untuk dokumen yang sudah disetujui atau ditolak, pilih **New version**: formulir terbuka dengan data dokumen dan nomor versi berikutnya.

Pilih **Acknowledge** untuk mengonfirmasi bahwa Anda telah membaca versi dokumen yang disetujui; konfirmasi dicatat satu kali per versi di list Document Acknowledgements. Beberapa dokumen dapat dikonfirmasi sekaligus dengan **Acknowledge selected**. Tab **Related** pada detail rekaman menampilkan semua versi dokumen dengan judul yang sama.

### 5.11 Operations overview dan Administration

Layar **Operations overview** hanya tampil bagi anggota EELP HR, EELP Finance, dan EELP Administrators. Layar ini menampilkan angka operasional yang diperbarui flow setiap 30 menit. Pilih sebuah angka untuk membuka daftar yang sudah tersaring, misalnya **Leave requests awaiting decision** membuka layar **Leave** dengan view **All leave** dan chip **Submitted**. Layar **Administration** hanya tampil bagi EELP Administrators dan menampilkan sumber data, rilis, waktu dan durasi pemuatan terakhir, tema dan lebar layar, status konteks pengguna, atasan di direktori, keanggotaan grup, peran Home, jumlah baris setiap koleksi terhadap batas 2000 baris, dan pesan galat terakhir.

## 6. Penerapan

Penerapan dilakukan oleh EELP Administrators yang juga memiliki izin Site Owner (pemilik situs). Prasyaratnya adalah PowerShell 7, modul `PnP.PowerShell`, dan app registration di Microsoft Entra ID dengan izin delegasi SharePoint. Tidak ada client secret yang digunakan; autentikasi dilakukan secara interaktif. Templat dan skrip memakai nama permission level berbahasa Inggris, sehingga situs harus berbahasa Inggris.

1. Jalankan validator: `python3 tests/validate.py`. Hasilnya harus `PASSED`.
2. Pada situs yang masih memakai rilis 1.0, jalankan `./scripts/Update-EELPRelease.ps1 -SiteUrl <url> -ClientId <id> -DryRun`, periksa rencananya, lalu jalankan kembali tanpa `-DryRun`. Skrip ini mencadangkan data ke CSV, mengubah tipe kolom, mengganti nilai status lama, menandai keputusan lama, dan menyesuaikan view.
3. Jalankan `./scripts/Deploy-EELP.ps1` dengan parameter yang sama; jalankan terlebih dahulu dengan `-DryRun`, lalu tanpa `-DryRun`. Setiap rilis wajib lolos pemeriksaan skema PnP sebelum diterapkan: `Read-PnPSiteTemplate -Path ./template/eelp.pnp.xml` harus memuat templat tanpa galat. `Deploy-EELP.ps1` menjalankan pemeriksaan ini sendiri dan berhenti bila templat ditolak.
4. Jalankan `./scripts/Set-EELPSecurity.ps1` untuk membuat grup, permission level, izin list, dan izin folder. Skrip ini aman dijalankan berulang kali dan diakhiri dengan pemeriksaan kepatuhan. Akun site collection administrator yang tetap memiliki akses pada folder departemen dicantumkan dalam hasil skrip dan perlu diperiksa pada tinjauan hak akses.
5. Bila diperlukan, impor data contoh dengan `./scripts/Import-SampleData.ps1`.
6. Impor flow dari folder `flow/` sesuai `docs/flow-deployment-guide.md`: buat connection reference, isi environment variable, lalu aktifkan flow.
7. Bangun atau perbarui aplikasi di Power Apps Studio berdasarkan `app/app-spec-sharepoint.md`, dengan urutan langkah di `docs/studio-build-checklist.md` (aplikasi live `bfcd97d9-68e8-4eea-a0e3-43d2a4d5515e` di environment `Default-f036fafc-8f94-4bf2-be83-7358053ccf04`), lalu jalankan daftar periksa `docs/visual-qa-checklist.md` sebelum publikasi. Flow SharePoint tersedia sebagai solusi siap impor `dist/EELP-Flows-SharePoint_1_3_0_0.zip` (belum pernah diimpor; langkah dan risikonya di `dist/README.md`). Berkas `.msapp` tidak disediakan karena tidak ada alat resmi untuk membuatnya dari kode sumber. Untuk aplikasi live yang belum memiliki berkas media dan App.OnStart rilis 1.3, gunakan varian siap tempel di `app/src/paste/` (tanpa ikon, tanpa variabel tema, warna dan ukuran ditulis langsung); langkahnya ada di `app/src/paste/README.md`. Rilis 1.3 menambahkan list Document Acknowledgements; jalankan `Deploy-EELP.ps1` (membuat list) dan `Set-EELPSecurity.ps1` (mengamankannya) terlebih dahulu.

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
3. Dengan `Deploy-EELP.ps1`, terapkan kembali templat rilis sebelumnya dari tag Git yang sesuai. Repositori belum memiliki tag; rilis 1.2 adalah commit `439f554`. Strategi rollback yang dijaga alat dijelaskan di `docs/packaging-deployment-runbook.md` bagian 7.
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
| Tabel kosong padahal data ada | Pilih **Clear filters**, lalu periksa view yang dipilih. Pada layar **Administration**, koleksi yang mencapai 2000 baris ditandai **Limit reached**. |
| Teks sulit dibaca | Pilih **Night mode** atau **Day mode** di header. |
| Saldo belum berubah setelah persetujuan | Periksa ledger Leave Balance Transactions. Status **Submitted** berarti pembukuan belum berjalan; status **Rejected** atau **Error** dijelaskan di Audit Note. |

## 10. Batasan

- Solusi telah divalidasi secara otomatis, termasuk simulasi seluruh skenario flow dan simulasi peran pengguna aplikasi. Aplikasi live masih memakai versi rilis 1.2 dengan enam layar; spesifikasi rilis 1.3 baru berlaku setelah dibangun di Power Apps Studio. Hasil yang masih memerlukan bukti langsung tercantum di `docs/qa-report.md`.
- Aplikasi disediakan sebagai spesifikasi untuk dibangun di Power Apps Studio, bukan sebagai berkas `.msapp`.
- Keputusan di aplikasi diterapkan flow paling lambat 15 menit setelah dicatat. Persetujuan melalui pesan Outlook atau Teams tidak lagi tersedia; pemberi persetujuan menerima email dengan tautan ke aplikasi. Setiap keputusan yang menunggu memakai sekitar 96 aksi flow per hari, sehingga kapasitas akun layanan membatasi jumlah keputusan yang dapat menunggu bersamaan (lihat `docs/flow-deployment-guide.md`).
- Flow persetujuan versi rilis 1.3 baru diuji dengan simulator dan belum diimpor ke tenant.
- Konfirmasi baca dokumen hanya mencakup dokumen yang dapat Anda baca: dokumen Anda sendiri, dan semua dokumen bagi EELP HR dan EELP Administrators. Kebijakan dari pengaju lain baru terlihat oleh semua karyawan setelah hak baca berkas kebijakan diperluas oleh pemilik situs.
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
| **Requested Decision** | Kolom di Approval Queue tempat aplikasi mencatat keputusan Anda (Approve, Reject, atau Delegate); flow mengubahnya menjadi Processed setelah diterapkan atau Refused bila ditolak. |
| **Approval Queue** | List berisi tugas persetujuan; setiap tugas hanya dapat dibaca oleh pemberi persetujuannya. |
| **Approval Matrix** | List yang menentukan pemberi persetujuan dokumen per jenis dokumen dan departemen. |
| **ledger** | Buku besar transaksi saldo cuti, yaitu list Leave Balance Transactions. Setiap pemotongan, pengembalian, dan koreksi dicatat di sini sebelum saldo diubah. |
| **pembukuan** | Penerapan satu transaksi ledger ke saldo cuti oleh flow EELP Leave Balance Posting. |
| **Idempotency Key** | Kunci unik berupa nomor permohonan dan jenis transaksi, misalnya `LV-20300304-081500-4821|Deduction`, yang mencegah pemotongan ganda. |
| **Processing Stage** | Kolom yang mencatat tahap kerja flow: **Not Started**, **In Review**, **Escalated**, **Finance Review**, **Finalized**, atau **Closed**. |
| **Audit Note** | Catatan otomatis tentang keputusan, eskalasi, dan penyebab status **Error**. |
| **Correlation ID** | Nama run flow yang memproses sebuah item, untuk menelusuri riwayat run. |
| **My workload** | Ringkasan pribadi di layar Home sesuai peran pengguna (Employee, Manager, atau Human Resources). |
| **My work** | Layar yang menggabungkan semua permohonan, tugas, persetujuan, tamu, aset, dan dokumen yang perlu dikonfirmasi milik pengguna. |
| **view tersimpan** | Pilihan di atas tabel yang menentukan data yang tampil, misalnya **My leave** atau **All leave**; view untuk seluruh organisasi hanya tampil bagi peran yang berwenang. |
| **chip filter** | Tombol kecil di atas tabel yang menyaring baris menurut status atau kategori dan menampilkan jumlahnya. |
| **drill-down** | Membuka daftar yang sudah tersaring dengan memilih sebuah angka di Home atau Operations overview. |
| **timeline audit** | Tab Timeline pada detail rekaman yang menampilkan riwayat rekaman dari yang terbaru. |
| **acknowledgement** | Konfirmasi baca atas satu versi dokumen yang disetujui, dicatat di list Document Acknowledgements. |
| **Operations overview** | Layar yang menampilkan angka operasional bagi EELP HR, EELP Finance, dan EELP Administrators. |
| **EELP Records Manager** | Permission level yang memungkinkan Human Resources atau Finance membaca semua item pada list yang berisi data karyawan, sesuai `docs/security-model.md`. |
| **environment variable** | Nilai konfigurasi per environment Power Platform, misalnya mailbox Human Resources atau ambang batas klaim. |
| **connection reference** | Penghubung antara flow dan koneksi akun layanan di dalam solusi. |

## 13. Pernyataan bantuan AI

Repositori ini disusun dengan bantuan AI (Kiro) di bawah arahan pemilik repositori, yang bertanggung jawab atas peninjauan dan penerimaan hasil. Seluruh data bersifat sintetis. Validasikan setiap artefak di environment non-produksi sebelum digunakan.
