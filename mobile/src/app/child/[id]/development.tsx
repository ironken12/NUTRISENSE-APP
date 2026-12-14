import { useLocalSearchParams } from 'expo-router';
import React, { useState } from 'react';
import { Pressable, View } from 'react-native';

import { Text } from '../../../components/Text';
import { Bubble, Button, Card, ErrorBox, H2, Loading, Row, Screen, StatusPill } from '../../../components/ui';
import { api, errorText } from '../../../lib/api';
import { useAuth } from '../../../lib/auth';
import type { Child, Development } from '../../../lib/types';
import { useApi } from '../../../lib/useApi';
import { colors, radius, statusColor, tones } from '../../../theme';

/** Optional, simple development checklist per domain + this week's play ideas. Not a diagnostic screening. */
export default function DevelopmentScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { t, user } = useAuth();
  const [allBusy, setAllBusy] = useState(false);
  const child = useApi<Child>(`/api/children/${id}`);
  const dev = useApi<Development>(`/api/children/${id}/development`);
  const [error, setError] = useState<string | null>(null);
  const name = child.data?.name.split(' ')[0] ?? '';

  const save = async (answers: Record<string, boolean>) => {
    setError(null);
    try {
      dev.setData(await api<Development>(`/api/children/${id}/development`, { body: { answers } }));
    } catch (e) {
      setError(errorText(e));
    }
  };
  const answer = (key: string, achieved: boolean) => save({ [key]: achieved });

  const d = dev.data;
  if (!d) return <Screen>{dev.error ? <ErrorBox message={dev.error} /> : <Loading />}</Screen>;
  const map = { on_track: 'ok', monitor: 'monitor', unknown: 'unknown' } as const;
  // One tap for the common case (the child can do everything asked); the ones left unanswered only.
  const unanswered = d.domains.flatMap((dom) => dom.items).filter((it) => it.achieved === null || it.achieved === undefined);
  const markAll = async () => {
    setAllBusy(true);
    await save(Object.fromEntries(unanswered.map((it) => [it.key, true])));
    setAllBusy(false);
  };

  return (
    <Screen>
      <Bubble mood="happy">{d.band_months ? `${t('devIntro')} ${name} (${d.band_months} ${t('months')}).` : t('devTooYoung')}</Bubble>
      {error && <ErrorBox message={error} />}
      {unanswered.length >= 2 && (
        <Card tint={tones.blue.bg}>
          <Button icon="checkmark-done" title={user?.role === 'caregiver' ? t('devAllBtn') : t('devAllBtnStaff')} loading={allBusy} onPress={() => void markAll()} />
          <Text style={{ color: colors.muted, fontSize: 12.5, marginTop: 6 }}>{t('devAllNote')}</Text>
        </Card>
      )}
      {user?.role === 'caregiver' && <Text style={{ color: colors.inkSoft, fontSize: 13.5, marginBottom: 12, marginHorizontal: 4 }}>👩‍⚕️ {t('devHelpers')}</Text>}
      {d.domains
        .filter((dom) => dom.items.length)
        .map((dom) => (
          <Card key={dom.key}>
            <H2 emoji={dom.emoji} right={<StatusPill status={map[dom.status]} label={t(`dev_${dom.status}`)} />}>
              {dom.label}
            </H2>
            {dom.items.map((it) => (
              <View key={it.key}>
                <Text style={{ fontWeight: '700', marginBottom: 8 }}>{it.text}</Text>
                <Row>
                  {[
                    { v: true, label: `✓ ${t('yesCan')}`, st: statusColor.ok },
                    { v: false, label: `… ${t('notYet')}`, st: statusColor.monitor },
                  ].map((o) => {
                    const on = it.achieved === o.v;
                    return (
                      <Pressable
                        key={String(o.v)}
                        onPress={() => answer(it.key, o.v)}
                        accessibilityRole="radio"
                        aria-checked={on}
                        style={{ flex: 1, minHeight: 48, borderRadius: radius.pill, alignItems: 'center', justifyContent: 'center', borderWidth: 1.5, borderColor: on ? o.st.fg : colors.border, backgroundColor: on ? o.st.bg : '#fff' }}
                      >
                        <Text style={{ fontWeight: '800', color: on ? o.st.fg : colors.text }}>{o.label}</Text>
                      </Pressable>
                    );
                  })}
                </Row>
              </View>
            ))}
          </Card>
        ))}
      <Card tint={tones.yellow.bg}>
        <H2 emoji="🗓️">{t('activitiesThisWeek')}</H2>
        {d.activities.map((a) => (
          <Row key={a.text} style={{ paddingVertical: 6, gap: 12 }}>
            <View style={{ width: 42, height: 42, borderRadius: 21, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' }}>
              <Text style={{ fontSize: 22 }}>{a.emoji}</Text>
            </View>
            <Text style={{ flex: 1, fontWeight: '700' }}>{a.text}</Text>
          </Row>
        ))}
      </Card>
      <Card tint={statusColor.info.bg}>
        {/* A calm note, not a warning: regular weight and the normal text colour. */}
        <Text style={{ color: colors.inkSoft, lineHeight: 22 }}>ℹ️ {d.note}</Text>
      </Card>
    </Screen>
  );
}
