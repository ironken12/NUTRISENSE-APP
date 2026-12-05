import { router } from 'expo-router';
import React from 'react';
import { View } from 'react-native';

import { fmtZ } from './AssessmentView';
import { Icon } from './Icon';
import { Text } from './Text';
import { Card, PressScale, Row, StatusMark } from './ui';
import { isStaff, useAuth } from '../lib/auth';
import { fmtNum } from '../lib/fun';
import type { Measurement } from '../lib/types';
import { colors, statusColor, tones } from '../theme';

/**
 * Head circumference with its WHO z-score, for health workers only (mothers never see it). Below -2 SD it asks for a
 * health worker's check and links to the development checklist. Not part of the risk model or triage.
 */
export function HeadCircumferenceCard({ m, childId }: { m: Measurement | null | undefined; childId: number | string }) {
  const { t, lang, user } = useAuth();
  if (!isStaff(user) || !m?.head_circumference_cm) return null;
  const cls = m.hcz_class ?? null;
  const st = cls === 'small' || cls === 'large' ? statusColor.action : statusColor.ok;
  const note = cls === 'small' ? t('hcSmallNote') : cls === 'large' ? t('hcLarge') : cls === 'normal' ? t('hcNormal') : '';
  return (
    <Card tint={cls === 'small' ? st.bg : undefined}>
      <Row style={{ gap: 12, alignItems: 'center' }}>
        <View style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: tones.lavender.bg, alignItems: 'center', justifyContent: 'center' }}>
          <Icon name="happy" size={22} color={tones.lavender.fg} />
        </View>
        <View style={{ flex: 1 }}>
          <Text style={{ fontSize: 13, color: colors.muted, fontWeight: '600' }}>{t('headCircShort')}</Text>
          <Text style={{ fontSize: 19, fontWeight: '900' }}>
            {fmtNum(m.head_circumference_cm, lang)} cm
            {m.hcz != null ? <Text style={{ fontSize: 15, fontWeight: '800', color: st.fg }}>{`  ${fmtZ(m.hcz, lang)} SD`}</Text> : null}
          </Text>
        </View>
      </Row>
      {note ? (
        <Row style={{ gap: 6, alignItems: 'flex-start', marginTop: 8 }}>
          <View style={{ marginTop: 6 }}>
            <StatusMark status={cls === 'normal' ? 'ok' : 'action'} size={8} />
          </View>
          <Text style={{ flex: 1, color: st.fg, fontWeight: cls === 'normal' ? '600' : '800', lineHeight: 20 }}>{note}</Text>
        </Row>
      ) : null}
      {cls === 'small' && (
        <PressScale accessibilityRole="link" onPress={() => router.push(`/child/${childId}/development`)}>
          <Row style={{ gap: 6, marginTop: 10 }}>
            <Icon name="list" size={18} color={colors.primary} />
            <Text style={{ color: colors.primary, fontWeight: '800' }}>{t('openDevChecklist')}</Text>
            <Icon name="chevron-forward" size={16} color={colors.primary} />
          </Row>
        </PressScale>
      )}
    </Card>
  );
}
