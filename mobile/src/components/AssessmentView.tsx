import { router } from 'expo-router';
import React, { useState } from 'react';
import { Linking, View } from 'react-native';

import { useAuth } from '../lib/auth';
import { fmtNum, formatDate } from '../lib/fun';
import { featureLabel } from '../lib/i18n';
import { motherStatus, stuntingVerdict, txt, zWords } from '../lib/status';
import type { Assessment, Facility, Lang } from '../lib/types';
import { colors, statusColor, StatusKey } from '../theme';
import { AudioButton } from './AudioButton';
import { Mascot } from './Mascot';
import { Escalation } from './SymptomTiles';
import { Text } from './Text';
import { Bar, Button, Card, H2, ListRow, MoreLink, P, RiskBadge, Row, SourceTag, StatusPill } from './ui';

export function fmtZ(z: number | null | undefined, lang: Lang = 'en') {
  return z === null || z === undefined ? '–' : `${z > 0 ? '+' : ''}${fmtNum(z, lang, 1, true)}`;
}

const TREND: Record<string, { key: StatusKey; id: string; en: string }> = {
  projected_stunting: { key: 'action', id: 'Pertambahan tinggi melambat', en: 'Height gain is slowing' },
  declining: { key: 'monitor', id: 'Sedikit melambat', en: 'Slowing a little' },
  catching_up: { key: 'ok', id: 'Mulai mengejar', en: 'Catching up' },
  stable: { key: 'ok', id: 'Stabil', en: 'Stable' },
  insufficient_history: { key: 'unknown', id: 'Perlu lebih banyak pengukuran', en: 'Needs more measurements' },
  no_data: { key: 'unknown', id: 'Belum ada data', en: 'No data' },
};

/** A health worker's review, visually distinct from AI guidance. */
export function ProReviewCard({ a }: { a: Assessment }) {
  const { t, lang } = useAuth();
  if (!a.reviewed_at) return null;
  return (
    <Card tint={statusColor.info.bg}>
      <SourceTag kind="pro" />
      <Text style={{ fontWeight: '800', color: statusColor.info.fg }}>
        {t('reviewedBy')} {a.reviewed_by_name ?? '–'}
      </Text>
      <Text style={{ color: statusColor.info.fg, fontSize: 13 }}>{formatDate(a.reviewed_at, lang, true)}</Text>
      {a.review_note ? <P style={{ marginTop: 6 }}>“{a.review_note}”</P> : null}
    </Card>
  );
}

function FactorRow({ name, value, status }: { name: string; value: string; status: StatusKey }) {
  return (
    <Row style={{ justifyContent: 'space-between', paddingVertical: 8, borderBottomWidth: 1, borderColor: colors.border }}>
      <Text style={{ flex: 1, fontWeight: '700' }}>{name}</Text>
      <StatusPill status={status} label={value} />
    </Row>
  );
}

/**
 * "Is my child stunted?": one clear answer from the height just entered, with where the child sits on the
 * WHO height-for-age scale. Shown first, for mothers and staff alike.
 */
export function StuntingCheck({ a }: { a: Assessment }) {
  const { t, lang, user } = useAuth();
  const f = a.features as Record<string, number | null>;
  const haz = f.haz;
  const v = stuntingVerdict(haz, lang, { trend: a.trend?.status, risk: a.model_risk_level ?? a.risk_level });
  if (!v || haz == null) return null;
  // Scale from -4 to +2: the marker shows where the child is; the bands are the WHO cut-offs.
  const lo = -4, hi = 2;
  const pos = ((Math.max(lo, Math.min(hi, haz)) - lo) / (hi - lo)) * 100;
  const band = (from: number, to: number, c: string) => (
    <View style={{ position: 'absolute', left: `${((from - lo) / (hi - lo)) * 100}%`, width: `${((to - from) / (hi - lo)) * 100}%`, top: 0, bottom: 0, backgroundColor: c }} />
  );
  return (
    <Card tint={statusColor[v.key].bg} style={{ borderColor: statusColor[v.key].mark, borderWidth: 1.5 }}>
      <Text style={{ fontWeight: '800', color: colors.muted, fontSize: 13 }}>📏 {t(user?.role === 'caregiver' ? 'stuntCheckQ' : 'stuntCheckQStaff')}</Text>
      <Text accessibilityRole="header" style={{ fontSize: 20, fontWeight: '900', color: statusColor[v.key].fg, marginTop: 4 }}>{v.title}</Text>
      <Text style={{ marginTop: 4 }}>{v.text}</Text>
      <View accessibilityLabel={`${t('stuntScale')} ${fmtZ(haz, lang)}`} style={{ marginTop: 12, height: 12, borderRadius: 6, overflow: 'hidden', backgroundColor: statusColor.ok.mark }}>
        {band(-4, -3, statusColor.urgent.mark)}
        {band(-3, -2, statusColor.action.mark)}
        {band(-2, -1, statusColor.monitor.mark)}
      </View>
      <View style={{ height: 14 }}>
        <View style={{ position: 'absolute', left: `${pos}%`, marginLeft: -7, top: -2, width: 0, height: 0, borderLeftWidth: 7, borderRightWidth: 7, borderBottomWidth: 10, borderLeftColor: 'transparent', borderRightColor: 'transparent', borderBottomColor: colors.text }} />
      </View>
      <Row style={{ justifyContent: 'space-between' }}>
        <Text style={{ fontSize: 11, color: colors.muted }}>{t('stuntScaleShort')}</Text>
        <Text style={{ fontSize: 11, color: colors.muted }}>{t('stuntScaleNormal')}</Text>
      </Row>
      <Text style={{ fontSize: 12, color: colors.muted, marginTop: 6 }}>
        {t('stuntScale')} {fmtZ(haz, lang)} · {t('stuntLine')}
      </Text>
    </Card>
  );
}

type Props = { a: Assessment; compact?: boolean; hideEmergency?: boolean; facility?: Facility | null; kaderPhone?: string | null; explain?: boolean };

function MotherResult({ a, compact, hideEmergency, facility, kaderPhone, explain }: Props) {
  const { t, lang } = useAuth();
  const [why, setWhy] = useState(false);
  const st = motherStatus(a);
  const f = a.features as Record<string, number | null | string[]>;
  const codes = new Set(a.triage.actions.map((x) => x.code));
  const emergency = a.triage.urgency === 'emergency';
  // "See a doctor within 48 hours" must be the first thing the mother reads (and hears), not hidden behind
  // "measure again in 2 weeks": it is the step that gets a high-risk child to care.
  const doctorSoon = !emergency && (a.triage.urgency === 'doctor_48h' || codes.has('doctor_48h'));
  const id = a.child_id;

  // One line each: an icon and a few words. The long triage text stays in "Kenapa?". With `explain` (the symptom
  // check), each line also shows the one-sentence reason from the triage output.
  const whyOf = (code: string) => (explain ? a.triage.actions.find((x) => x.code === code)?.why : undefined);
  const measureCode = codes.has('remeasure_2w') ? 'remeasure_2w' : ['kader_visit', 'next_posyandu', 'posyandu_monthly'].find((c) => codes.has(c)) ?? '';
  const actions: { emoji: string; title: string; why?: string; go?: () => void }[] = [];
  if (emergency) {
    actions.push({ emoji: '🏥', title: t('actGoNow'), why: whyOf('go_facility_now') });
    if (codes.has('keep_breastfeeding')) actions.push({ emoji: '🤱', title: t('actKeepFeeding'), why: whyOf('keep_breastfeeding') });
  } else {
    if (doctorSoon)
      actions.push({ emoji: '🏥', title: t('actSeeDoctor48h'), why: whyOf('doctor_48h') });
    actions.push({ emoji: '📏', title: codes.has('remeasure_2w') ? `${t('actMeasureNext')} · ${t('in2Weeks')}` : t('actMeasureNext'), why: whyOf(measureCode), go: () => router.push(`/child/${id}/measure`) });
    if (Number(f.age_months) < 6) actions.push({ emoji: '🤱', title: t('asiOnly'), why: whyOf('follow_nutrition_plan'), go: () => router.push(`/child/${id}/asi`) });
    else actions.push({ emoji: '🍽️', title: t('actWatchMeals'), why: whyOf('follow_nutrition_plan'), go: () => router.push(`/child/${id}/meal?action=manual`) });
    actions.push({ emoji: '📅', title: t('actFollowPlan'), why: whyOf('follow_nutrition_plan'), go: () => router.push(`/child/${id}/nutrition`) });
    if (codes.has('ors_zinc')) actions.push({ emoji: '💊', title: t('actOrs'), why: whyOf('ors_zinc') });
    actions.push({ emoji: '👩‍⚕️', title: t('actDiscuss'), why: explain ? t('whyDiscuss') : undefined });
  }

  const diarrhea = f.diarrhea ? t('fDiarrhea') : f.fever ? t('fFever') : f.respiratory ? t('fCough') : null;
  const trend = TREND[a.trend?.status ?? 'no_data'] ?? TREND.no_data;
  const hz = zWords(f.haz as number | null, lang, 'height');
  const wz = zWords(f.waz as number | null, lang, 'weight');
  // The one short explanation: the first growth sign that is not on track, in plain words.
  const line = emergency
    ? t('urgentSupportive')
    : hz.key !== 'ok' && hz.key !== 'unknown'
      ? `${t('height_short')} ${hz.text.toLowerCase()}.`
      : wz.key !== 'ok' && wz.key !== 'unknown'
        ? `${t('weight_short')} ${wz.text.toLowerCase()}.`
        : st.key === 'ok'
          ? t('celebrate')
          : t('supportive');

  return (
    <>
      {/* One red warning per screen: skip it when the screen already shows its own (e.g. symptom checker with a call button). */}
      {emergency && !hideEmergency && <Escalation facility={facility} phone={kaderPhone} />}
      {!compact && <StuntingCheck a={a} />}

      <Card>
        <SourceTag kind="ai" />
        <Row style={{ gap: 12, alignItems: 'flex-start' }}>
          <Mascot size={54} mood={st.key === 'ok' ? 'cheer' : st.key === 'urgent' ? 'caring' : 'thinking'} />
          <View style={{ flex: 1, gap: 4 }}>
            <Text style={{ fontSize: 17, fontWeight: '800', color: statusColor[st.key].fg }}>{txt(emergency ? st.label : st.headline, lang)}</Text>
            <Text style={{ color: colors.muted }}>{line}</Text>
            <AudioButton text={`${txt(emergency ? st.label : st.headline, lang)}. ${line} ${actions.map((x) => x.title).join('. ')}`} />
          </View>
        </Row>
        {!compact && <MoreLink label={t('seeReasons')} open={why} onPress={() => setWhy(!why)} />}
        {why && (
          <View>
            <FactorRow name={t('fHeightAge')} value={hz.text} status={hz.key} />
            <FactorRow name={t('fWeightAge')} value={wz.text} status={wz.key} />
            <FactorRow name={t('fTrend')} value={trend[lang]} status={trend.key} />
            <FactorRow
              name={t('fWeightGain')}
              value={Number(f.weight_not_gaining) >= 2 ? t('twoT') : Number(f.weight_not_gaining) === 1 ? t('oneT') : t('gainOk')}
              status={Number(f.weight_not_gaining) >= 2 ? 'action' : Number(f.weight_not_gaining) === 1 ? 'monitor' : 'ok'}
            />
            <FactorRow
              name={t('fDiet')}
              value={f.dietary_diversity == null ? t('fNoMeals') : `${Math.round(Number(f.dietary_diversity))}/8 ${t('groups')}`}
              status={f.dietary_diversity == null ? 'unknown' : (f.dietary_diversity as number) >= 5 ? 'ok' : 'monitor'}
            />
            {diarrhea && <FactorRow name={t('fSymptoms')} value={diarrhea} status="monitor" />}
            <MoreLink label={t('analysisDetail')} onPress={() => router.push(`/child/${id}/analysis`)} />
          </View>
        )}
      </Card>

      <Card>
        <H2>{t('whatMomCanDo')}</H2>
        {actions.map((x) => (
          <ListRow key={x.title} emoji={x.emoji} title={x.title} subtitle={x.why} onPress={x.go} right={x.go ? undefined : <View />} />
        ))}
        {/* The call button sits right under the actions, so "go to the doctor" comes with the number to ring. */}
        {doctorSoon && facility?.phone ? (
          <Button small icon="call" title={`${t('call')} ${facility.name}`} onPress={() => Linking.openURL(`tel:${facility.phone}`)} />
        ) : null}
      </Card>

      <Text style={{ color: colors.muted, fontSize: 12, textAlign: 'center', marginBottom: 14 }}>{t('notDiagnosis')}</Text>
      <ProReviewCard a={a} />
    </>
  );
}

/** Z-scores, model confidence and feature contributions: only for those who want them. */
export function TechnicalDetails({ a }: { a: Assessment }) {
  const { t, lang } = useAuth();
  const f = a.features as Record<string, number | null>;
  const maxC = Math.max(...a.explanation.map((e) => Math.abs(e.contribution)), 0.01);
  const stunting = a.probabilities.stunting;
  return (
    <View style={{ marginTop: 8 }}>
      <Text style={{ color: colors.muted, fontSize: 13 }}>
        HAZ {fmtZ(f.haz, lang)} · WAZ {fmtZ(f.waz, lang)} · WHZ {fmtZ(f.whz, lang)}
        {stunting === undefined ? ` · ${t('confidence')} ${Math.round(a.confidence * 100)}%` : ''}
      </Text>
      <Text style={{ color: colors.muted, fontSize: 13, marginBottom: 6 }}>
        {stunting !== undefined
          ? `${t('pStunting')} ${Math.round(stunting * 100)}%`
          : `P(low/med/high) = ${Math.round((a.probabilities.low ?? 0) * 100)} / ${Math.round((a.probabilities.medium ?? 0) * 100)} / ${Math.round((a.probabilities.high ?? 0) * 100)}%`}
      </Text>
      {a.explanation.map((e) => (
        <View key={e.feature} style={{ marginTop: 8 }}>
          <Row style={{ justifyContent: 'space-between' }}>
            <Text style={{ fontSize: 14 }}>{featureLabel(e.feature, e.value, lang)}</Text>
            <Text style={{ color: e.contribution > 0 ? colors.danger : colors.ok, fontWeight: '800', fontSize: 14 }}>
              {e.contribution > 0 ? '▲' : '▼'} {Math.abs(e.contribution * 100).toFixed(0)}
            </Text>
          </Row>
          <Bar pct={(Math.abs(e.contribution) / maxC) * 100} color={e.contribution > 0 ? colors.primary : colors.mint} warnBelow={0} />
        </View>
      ))}
    </View>
  );
}

/** Staff keep the clinical view (level, urgency, confidence, factors), still labelled as AI output. */
function StaffResult({ a, compact, hideEmergency, explain }: Props) {
  const { t, lang, user } = useAuth();
  const [tech, setTech] = useState(false);
  const emergency = a.triage.urgency === 'emergency';
  // A clinical rule (e.g. swollen feet, very low z-score) decides the level, not the model's guess: say so,
  // instead of showing a low model percentage next to "Darurat".
  const byRule = !!a.guardrail || emergency;
  const kader = user?.role === 'kader';
  return (
    <>
      {emergency && !hideEmergency && (
        <Card tint={statusColor.urgent.bg} style={{ borderColor: colors.danger, borderWidth: 2 }}>
          <Text style={{ color: statusColor.urgent.fg, fontWeight: '900', fontSize: 17 }}>🚨 {t('dangerTitle')}</Text>
          <Text style={{ marginTop: 6 }}>{a.triage.actions[0]?.text}</Text>
        </Card>
      )}
      {!compact && <StuntingCheck a={a} />}
      <Card>
        <SourceTag kind="ai" />
        <Row style={{ justifyContent: 'space-between' }}>
          <RiskBadge level={a.risk_level} large clinical />
          <Text style={{ color: colors.muted, fontSize: 13 }}>{formatDate(a.created_at, lang, true)}</Text>
        </Row>
        <Text style={{ fontWeight: '800', marginTop: 6 }}>{t(`urgency_${a.triage.urgency}`)}</Text>
        <Text style={{ color: colors.muted, fontSize: 13 }}>
          {byRule
            ? t('setByRule')
            : kader
              ? ''
              : a.probabilities.stunting !== undefined
                ? `${t('pStunting')} ${Math.round(a.probabilities.stunting * 100)}%`
                : `${t('confidence')} ${Math.round(a.confidence * 100)}%`}
          {a.needs_review && !a.reviewed_at ? `${byRule || !kader ? ' · ' : ''}⏳ ${t('needsReview')}` : ''}
        </Text>
      </Card>
      <Card>
        <H2 emoji="🔍">{t('whyRisk')}</H2>
        {a.reasons.map((r) => (
          <P key={r.code + r.text}>• {r.text}</P>
        ))}
      </Card>
      <Card>
        <H2 emoji="🗺️">{t('whatToDo')}</H2>
        {a.triage.actions.map((x, i) => (
          <View key={x.code}>
            <P>
              {i + 1}. {x.text}
            </P>
            {explain && x.why ? <Text style={{ color: colors.muted, fontSize: 13, marginLeft: 16, marginBottom: 4 }}>{x.why}</Text> : null}
          </View>
        ))}
        {a.triage.supplies.length > 0 && (
          <Text style={{ marginTop: 6, fontWeight: '700' }}>🎁 {a.triage.supplies.map((s) => `${s.quantity}× ${s.name}`).join(', ')}</Text>
        )}
        <P muted style={{ fontSize: 13, marginTop: 6 }}>{a.triage.disclaimer}</P>
      </Card>
      {/* Model internals are for officers and doctors who ask for them; Kader act on the reasons above. */}
      {!compact && !kader && (
        <>
          <MoreLink label={t('technicalDetails')} open={tech} onPress={() => setTech(!tech)} />
          {tech && (
            <Card>
              <H2 emoji="🤖">{t('aiFactors')}</H2>
              <TechnicalDetails a={a} />
            </Card>
          )}
        </>
      )}
      <ProReviewCard a={a} />
    </>
  );
}

export function AssessmentView(props: Props) {
  const { user } = useAuth();
  return user?.role === 'caregiver' ? <MotherResult {...props} /> : <StaffResult {...props} />;
}
