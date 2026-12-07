import { router } from 'expo-router';
import React, { useState } from 'react';
import { View } from 'react-native';

import { Text } from '../components/Text';
import { Button, Card, ErrorBox, H2, P, Row, Screen, Segmented } from '../components/ui';
import { errorText } from '../lib/api';
import { useAuth } from '../lib/auth';
import type { Lang } from '../lib/types';
import { colors, tones } from '../theme';

/** A guided tour of the demo for a first-time visitor (a lecturer or examiner): what to try as each role, and where.
 *  Public (no login needed), opened from the login screen. Each role has a button that logs in as its demo account. */
type Step = [string, string]; // what to do, what you see
type Role = { emoji: string; who: string; email: string; tint: string; steps: Step[] };

const DEMO_PASSWORD = 'Demo1234!';

const TOUR: Record<Lang, { intro: string; notesTitle: string; notes: string[]; login: string; roles: Role[] }> = {
  en: {
    intro: 'Four roles share one record of each child. Try them in this order: what the mother does at home reaches the Kader, the health office and the doctor, and their answers come back to her phone. Every account uses the password Demo1234!. About 15 minutes in total.',
    notesTitle: 'Good to know',
    notes: [
      'All names, children and numbers are demo data.',
      'AI results are decision support for health workers, not a diagnosis. Every AI result is labelled and can be checked by a doctor.',
      'Switch language at any time: on the login screen, or Profile → Settings.',
      'Without signal, measurements, meals and danger reports are saved on the phone and sent later.',
      'On this demo, recognising food in a photo is turned off (it needs a paid AI key): in NutriScan, tap "No photo" and pick the foods yourself. Nuri answers from its built-in health guide.',
      'This demo server may go back to the original demo data from time to time.',
    ],
    login: 'Log in as',
    roles: [
      {
        emoji: '🤱', who: 'Mother: Ibu Maria (Budi, 2 y 6 m, and Adel; 24 weeks pregnant)', email: 'ibu.maria@nutrisense.id', tint: tones.orange.bg,
        steps: [
          ['Home → Budi (at the top) → tap his card', 'His growth status in plain words, the WHO growth chart and what to do next. "Analysis details" shows the AI stunting risk and its reasons.'],
          ['Home → Record growth (4 steps)', 'Enter a weight and height: the result is explained in plain words. Impossible numbers are blocked.'],
          ['Home → Check symptoms', 'Tap "Convulsions": an urgent red alert with buttons for the Puskesmas, 119 and the Kader. Type "no fever, just a cold": it stays calm.'],
          ['Scan (middle tab) → No photo', 'Pick egg, spinach and rice → the best dish for Budi’s age, the recipe, a shopping list with prices, then log it as a meal.'],
          ['Nuri tab', 'Tap a suggested question for a short answer. A danger sign in a question is answered with "go to the Puskesmas now".'],
          ['Packages tab', 'A nutrition package with its QR code and 6-digit code for the smart locker.'],
          ['Home → Mom (at the top)', 'Her pregnancy: Mother check (MUAC and Hb), Antenatal visits K1–K6, Danger signs (report one, then see it as the Kader), Birth plan, and the code for the midwife.'],
          ['Budi’s page → Data & privacy', 'Export his record as HL7 FHIR, and per-permission privacy switches.'],
        ],
      },
      {
        emoji: '🏡', who: 'Kader: Martha Lay (community health volunteer, Oesapa)', email: 'kader.oesapa@nutrisense.id', tint: tones.green.bg,
        steps: [
          ['Home', 'Danger reports from pregnant mothers pinned on top, area counts (red, orange, green) and visit priorities with search and filters.'],
          ['Tap a child → Record growth', 'Measuring at the posyandu, recorded as "measured by the Kader". "Send to SATUSEHAT (FHIR)" sends the record to the national platform (demo).'],
          ['Cases tab → Budi', 'Change the case status and write a note. Turn on "Share this note with the family": Ibu Maria then sees it on Budi’s page.'],
          ['Home → Pregnant mothers → See all', 'Filter at-risk or unchecked mothers; add a new pregnant mother in 4 steps.'],
          ['A red danger report on Home', 'Appears when a mother reports a danger sign. Open it: "I have contacted her", then record the outcome. The alert stays until an outcome is recorded.'],
          ['Home → Locker pickup', 'Type a mother’s 6-digit code to open the locker and hand over the package.'],
        ],
      },
      {
        emoji: '🏥', who: 'Health office: dr. Agnes Tallo (Dinas Kesehatan)', email: 'officer@nutrisense.id', tint: tones.lavender.bg,
        steps: [
          ['Dashboard', 'Children, stunting rate, urgent cases, the village map, the stunting forecast and pregnant-mother indicators.'],
          ['Dashboard → Technical details', 'The risk model (ifls5-lr-2): AUC and recall with 95% confidence intervals, comparison with the earlier model and a simple rule, and its limits.'],
          ['Cases tab', 'AI results waiting for review: set the correct risk level and add a note.'],
          ['Logistics → Supply requests', 'Open a request: every way to deliver it (locker stock or a supply hub) with the reason each is or isn’t possible. Approve: a pickup code is made.'],
          ['Logistics → Lockers', 'Stock per locker and hub, restocking, and a delivery simulation.'],
          ['Profile → Facility portal (demo)', 'Play the Puskesmas: enter a mother’s code and check-up results; they appear on her phone, and high blood pressure is flagged.'],
        ],
      },
      {
        emoji: '🩺', who: 'Doctor: dr. Yohanes Benu, Sp.A (paediatrician)', email: 'doctor@nutrisense.id', tint: tones.blue.bg,
        steps: [
          ['Cases tab → Budi', 'Check the AI result, write a clinical note and refer. Only a doctor or officer can lower a high-risk result.'],
          ['Logistics → Supply requests', 'Approve items that need a prescription.'],
          ['Home', 'Danger reports from pregnant mothers, with the follow-up on the pregnancy page.'],
        ],
      },
    ],
  },
  id: {
    intro: 'Empat peran berbagi satu catatan untuk setiap anak. Coba sesuai urutan ini: yang dilakukan ibu di rumah sampai ke Kader, Dinas Kesehatan dan dokter, lalu jawaban mereka kembali ke HP ibu. Semua akun memakai kata sandi Demo1234!. Sekitar 15 menit.',
    notesTitle: 'Perlu diketahui',
    notes: [
      'Semua nama, anak dan angka adalah data demo.',
      'Hasil AI adalah bantuan keputusan untuk tenaga kesehatan, bukan diagnosis. Setiap hasil AI diberi label dan dapat diperiksa dokter.',
      'Bahasa bisa diganti kapan saja: di halaman masuk, atau Profil → Pengaturan.',
      'Tanpa sinyal, pengukuran, catatan makan dan laporan tanda bahaya disimpan di HP dan dikirim nanti.',
      'Di demo ini, pengenalan makanan dari foto dimatikan (perlu kunci AI berbayar): di NutriScan, tekan "Tanpa foto" dan pilih makanannya sendiri. Nuri menjawab dari panduan kesehatan bawaannya.',
      'Server demo ini sewaktu-waktu bisa kembali ke data demo awal.',
    ],
    login: 'Masuk sebagai',
    roles: [
      {
        emoji: '🤱', who: 'Ibu: Ibu Maria (Budi, 2 th 6 bl, dan Adel; hamil 24 minggu)', email: 'ibu.maria@nutrisense.id', tint: tones.orange.bg,
        steps: [
          ['Beranda → Budi (di atas) → ketuk kartunya', 'Status pertumbuhan dalam kata sederhana, grafik WHO dan langkah berikutnya. "Detail analisis" menampilkan risiko stunting dari AI beserta alasannya.'],
          ['Beranda → Catat tumbuh (4 langkah)', 'Isi berat dan tinggi: hasilnya dijelaskan dengan kata sederhana. Angka yang tidak mungkin ditolak.'],
          ['Beranda → Cek gejala', 'Ketuk "Kejang": peringatan merah dengan tombol Puskesmas, 119 dan Kader. Tulis "tidak demam, cuma pilek": tetap tenang.'],
          ['Scan (tab tengah) → Tanpa foto', 'Pilih telur, bayam dan nasi → menu terbaik untuk usia Budi, resep, daftar belanja dengan harga, lalu catat sebagai makanan.'],
          ['Tab Nuri', 'Ketuk ide pertanyaan untuk jawaban singkat. Pertanyaan berisi tanda bahaya dijawab "segera ke Puskesmas".'],
          ['Tab Paket', 'Paket gizi dengan QR dan kode 6 digit untuk loker pintar.'],
          ['Beranda → Bunda (di atas)', 'Kehamilannya: cek ibu (LiLA dan Hb), periksa hamil K1–K6, tanda bahaya (laporkan satu, lalu lihat sebagai Kader), rencana persalinan, dan kode untuk bidan.'],
          ['Halaman Budi → Data & privasi', 'Ekspor catatan sebagai HL7 FHIR, dan sakelar izin per data.'],
        ],
      },
      {
        emoji: '🏡', who: 'Kader: Martha Lay (kader posyandu Oesapa)', email: 'kader.oesapa@nutrisense.id', tint: tones.green.bg,
        steps: [
          ['Beranda', 'Laporan tanda bahaya ibu hamil di paling atas, jumlah anak per status (merah, oranye, hijau) dan prioritas kunjungan dengan cari dan filter.'],
          ['Ketuk anak → Catat tumbuh', 'Mengukur di posyandu, tercatat "diukur oleh Kader". "Kirim ke SATUSEHAT (FHIR)" mengirim catatan ke platform nasional (demo).'],
          ['Tab Kasus → Budi', 'Ubah status kasus dan tulis catatan. Nyalakan "Bagikan catatan ini ke keluarga": Ibu Maria melihatnya di halaman Budi.'],
          ['Beranda → Ibu hamil → Lihat semua', 'Filter ibu berisiko atau belum dicek; tambah ibu hamil baru dalam 4 langkah.'],
          ['Laporan tanda bahaya merah di Beranda', 'Muncul saat ibu melaporkan tanda bahaya. Buka: "Sudah saya hubungi", lalu catat hasilnya. Peringatan tetap ada sampai hasil dicatat.'],
          ['Beranda → Pengambilan loker', 'Masukkan kode 6 digit ibu untuk membuka loker dan menyerahkan paket.'],
        ],
      },
      {
        emoji: '🏥', who: 'Dinas Kesehatan: dr. Agnes Tallo', email: 'officer@nutrisense.id', tint: tones.lavender.bg,
        steps: [
          ['Dasbor', 'Jumlah anak, angka stunting, kasus mendesak, peta desa, proyeksi stunting dan indikator ibu hamil.'],
          ['Dasbor → Detail teknis', 'Model risiko (ifls5-lr-2): AUC dan recall dengan interval kepercayaan 95%, perbandingan dengan model sebelumnya dan aturan sederhana, serta keterbatasannya.'],
          ['Tab Kasus', 'Hasil AI yang menunggu tinjauan: tetapkan tingkat risiko yang benar dan tambah catatan.'],
          ['Logistik → Permintaan paket', 'Buka permintaan: semua jalur pengiriman (stok loker atau gudang) beserta alasan bisa atau tidaknya. Setujui: kode ambil dibuat.'],
          ['Logistik → Loker', 'Stok per loker dan gudang, isi ulang, dan simulasi pengiriman.'],
          ['Profil → Portal Puskesmas (demo)', 'Berperan sebagai Puskesmas: isi kode ibu dan hasil periksa; hasilnya masuk ke HP ibu, dan tekanan darah tinggi ditandai.'],
        ],
      },
      {
        emoji: '🩺', who: 'Dokter: dr. Yohanes Benu, Sp.A', email: 'doctor@nutrisense.id', tint: tones.blue.bg,
        steps: [
          ['Tab Kasus → Budi', 'Periksa hasil AI, tulis catatan klinis dan rujuk. Hanya dokter atau petugas yang bisa menurunkan hasil risiko tinggi.'],
          ['Logistik → Permintaan paket', 'Menyetujui barang yang memerlukan resep.'],
          ['Beranda', 'Laporan tanda bahaya ibu hamil, dengan tindak lanjut di halaman kehamilan.'],
        ],
      },
    ],
  },
};

export default function Tour() {
  const { lang, setLang, login } = useAuth();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const tour = TOUR[lang];

  const loginAs = async (email: string) => {
    setBusy(email);
    setError(null);
    try {
      await login(email, DEMO_PASSWORD);
      router.replace('/');
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(null);
    }
  };

  return (
    <Screen>
      <Segmented
        value={lang}
        onChange={(l) => void setLang(l).catch(() => undefined)}
        options={[
          { value: 'id', label: '🇮🇩 Indonesia' },
          { value: 'en', label: '🇬🇧 English' },
        ]}
      />
      <Card>
        <P>{tour.intro}</P>
      </Card>
      {error && <ErrorBox message={error} />}
      {tour.roles.map((r, ri) => (
        <Card key={r.email} tint={r.tint}>
          <H2 emoji={r.emoji}>{`${ri + 1}. ${r.who}`}</H2>
          {r.steps.map(([what, see], i) => (
            <Row key={what} style={{ alignItems: 'flex-start', marginBottom: 10 }}>
              <View style={{ width: 26, height: 26, borderRadius: 13, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center', marginTop: 1 }}>
                <Text style={{ fontWeight: '800', color: colors.primaryDark, fontSize: 13 }}>{i + 1}</Text>
              </View>
              <View style={{ flex: 1 }}>
                <Text style={{ fontWeight: '800', fontSize: 15, lineHeight: 21 }}>{what}</Text>
                <Text style={{ color: colors.muted, fontSize: 14, lineHeight: 20 }}>{see}</Text>
              </View>
            </Row>
          ))}
          <Text style={{ color: colors.muted, fontSize: 12, marginBottom: 6 }}>{r.email} · {DEMO_PASSWORD}</Text>
          <Button small title={`${tour.login} ${r.who.split(':')[0]}`} icon="log-in" loading={busy === r.email} disabled={!!busy} onPress={() => void loginAs(r.email)} />
        </Card>
      ))}
      <Card>
        <H2 emoji="ℹ️">{tour.notesTitle}</H2>
        {tour.notes.map((n) => (
          <Row key={n} style={{ alignItems: 'flex-start', marginBottom: 6 }}>
            <View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: colors.muted, marginTop: 8 }} />
            <Text style={{ flex: 1, fontSize: 14, lineHeight: 20 }}>{n}</Text>
          </Row>
        ))}
      </Card>
    </Screen>
  );
}
