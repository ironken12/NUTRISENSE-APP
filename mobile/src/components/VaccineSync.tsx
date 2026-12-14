import React, { useEffect, useState } from 'react';
import { Alert, Platform, View } from 'react-native';

import { api, errorText, NetworkError } from '../lib/api';
import { useAuth } from '../lib/auth';
import { formatDate } from '../lib/fun';
import type { ChildLink } from '../lib/types';
import { colors, radius, statusColor, tones } from '../theme';
import { AudioButton } from './AudioButton';
import { LinkCodeSheet } from './FacilityLink';
import { Icon } from './Icon';
import { Text } from './Text';
import { Bubble, Button, Card, ErrorBox, IconChip, Row, StatusPill } from './ui';

/**
 * Buku KIA: the family's link to the Puskesmas, so vaccines arrive by themselves (FHIR Immunization).
 * Mother: one consent for all her children (off); her family code and QR, the same as for her pregnancy, until the first
 * vaccine arrives (on); then one calm line with the code a tap away. Staff: one line, never the code.
 */
export function VaccineSyncCard({ childId, sync, caregiver, onChanged }: { childId: number | string; sync?: ChildLink; caregiver: boolean; onChanged: () => void }) {
  const { t, lang } = useAuth();
  const [link, setLink] = useState<ChildLink | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sheet, setSheet] = useState(false);
  const [justLinked, setJustLinked] = useState(false);
  const enabled = link?.enabled ?? sync?.enabled ?? false;

  // Only the mother asks for her code (and her children's names for the consent); staff never see it.
  useEffect(() => {
    if (!caregiver) return;
    api<ChildLink>(`/api/children/${childId}/link`).then(setLink).catch(() => undefined);
  }, [caregiver, childId, sync?.enabled]);

  const set = async (on: boolean) => {
    setBusy(true);
    setError(null);
    try {
      setLink(await api<ChildLink>(`/api/children/${childId}/link`, { body: { enabled: on } }));
      if (on) {
        setJustLinked(true);
        setTimeout(() => setJustLinked(false), 4000);
      }
      onChanged();
    } catch (e) {
      setError(e instanceof NetworkError ? t('flNoSignalOn') : errorText(e));
    } finally {
      setBusy(false);
    }
  };
  const confirmOff = () => {
    if (Platform.OS === 'web') {
      if (typeof window !== 'undefined' && window.confirm(t('vsOffConfirm'))) void set(false);
      return;
    }
    Alert.alert(t('vsOff'), t('vsOffConfirm'), [
      { text: t('cancel'), style: 'cancel' },
      { text: t('vsOff'), style: 'destructive', onPress: () => void set(false) },
    ]);
  };

  const facility = link?.facility ?? sync?.facility;
  const last = link?.last_sync_at ?? sync?.last_sync_at;

  if (!caregiver)
    return (
      <Card>
        <Row style={{ gap: 10 }}>
          <IconChip emoji="🏥" tone="blue" size={40} />
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={{ fontWeight: '800' }}>{enabled ? t('vsStaffOn') : t('vsInviteTitle')}</Text>
            <Text style={{ color: colors.muted, fontSize: 13 }}>
              {enabled ? `${facility ?? ''}${last ? `${facility ? ' · ' : ''}${t('vsLastSync')} ${formatDate(last, lang)}` : ''}` : t('vsStaffOff')}
            </Text>
          </View>
        </Row>
      </Card>
    );

  if (!enabled)
    return (
      <Card tint={tones.blue.bg}>
        <Row style={{ gap: 12, alignItems: 'flex-start' }}>
          <IconChip emoji="🏥" tone="blue" size={44} />
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={{ fontWeight: '800', fontSize: 17 }}>{t('vsInviteTitle')}</Text>
            <Text style={{ color: colors.muted, lineHeight: 20 }}>{t('vsInviteBody')}</Text>
          </View>
          <AudioButton text={`${t('vsInviteTitle')}. ${t('vsInviteBody')} ${t('vsConsentText')}`} compact />
        </Row>
        <View style={{ backgroundColor: '#fff', borderRadius: radius.md, padding: 12, marginTop: 12, gap: 4 }}>
          <Text style={{ fontWeight: '800', fontSize: 14 }}>{t('vsConsentTitle')}</Text>
          <Text style={{ fontSize: 14, lineHeight: 20 }}>{t('vsConsentText').replace('{names}', (link?.children ?? []).join(', ') || '…')}</Text>
        </View>
        {error && <ErrorBox message={error} />}
        <Button icon="link" title={t('vsAgree')} onPress={() => void set(true)} loading={busy} />
      </Card>
    );

  const code = link?.code;
  const sheetEl = code ? (
    <LinkCodeSheet code={code} facility={facility} visible={sheet} onClose={() => setSheet(false)} title="vsSheetTitle" body="vsSheetBody" />
  ) : null;

  // Vaccines already come in: one calm line; the code and the switch are a tap away.
  if (last && !justLinked)
    return (
      <Card>
        <Row style={{ gap: 10 }}>
          <IconChip emoji="🏥" tone="blue" size={40} />
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={{ fontWeight: '800' }}>✓ {t('vsOnTitle')}</Text>
            <Text style={{ color: colors.muted, fontSize: 13 }}>
              {facility ? `${facility} · ` : ''}
              {t('vsLastSync')} {formatDate(last, lang)}
            </Text>
          </View>
        </Row>
        <Row style={{ gap: 8, marginTop: 8 }}>
          {code ? (
            <View style={{ flex: 1 }}>
              <Button small variant="secondary" icon="qr-code" title={t('vsCodeBtn')} onPress={() => setSheet(true)} />
            </View>
          ) : null}
          <View style={{ flex: 1 }}>
            <Button small variant="ghost" title={t('vsOff')} onPress={confirmOff} loading={busy} />
          </View>
        </Row>
        {error && <ErrorBox message={error} />}
        {sheetEl}
      </Card>
    );

  return (
    <Card>
      {justLinked && <Bubble mood="cheer">{t('vsLinkedNow')}</Bubble>}
      <Row style={{ gap: 12, alignItems: 'flex-start' }}>
        <IconChip emoji="🏥" tone="blue" size={44} />
        <View style={{ flex: 1, gap: 4 }}>
          <Text style={{ fontWeight: '800', fontSize: 17 }}>{t('vsOnTitle')}</Text>
          <StatusPill status="ok" label={t('vsOn')} />
          {link?.children && link.children.length > 1 ? (
            <Text style={{ color: colors.muted, fontSize: 13 }}>
              {t('vsAllKids')} {link.children.join(', ')}
            </Text>
          ) : null}
          {facility || last ? (
            <Text style={{ color: colors.muted, fontSize: 13 }}>
              {facility ?? ''}
              {last ? `${facility ? ' · ' : ''}${t('vsLastSync')} ${formatDate(last, lang)}` : ''}
            </Text>
          ) : null}
        </View>
      </Row>
      {code ? (
        <>
          <View style={{ backgroundColor: colors.primarySoft, borderRadius: radius.lg, paddingVertical: 12, paddingHorizontal: 10, alignItems: 'center', marginTop: 12 }}>
            <Text style={{ color: colors.primaryDark, fontWeight: '600', fontSize: 14 }}>{t('vsCodeLabel')}</Text>
            <Text style={{ fontSize: 26, fontWeight: '900', color: colors.primaryDark, letterSpacing: 2 }} adjustsFontSizeToFit numberOfLines={1}>
              {code}
            </Text>
          </View>
          <Row style={{ gap: 8, alignItems: 'flex-start', marginTop: 8 }}>
            <Icon name="information-circle" size={18} color={statusColor.info.mark} />
            <Text style={{ flex: 1, color: colors.muted, fontSize: 13.5, lineHeight: 19 }}>{t('vsShowCode')}</Text>
          </Row>
          <Button variant="secondary" icon="qr-code" title={t('vsShowQr')} onPress={() => setSheet(true)} />
          {sheetEl}
        </>
      ) : null}
      {error && <ErrorBox message={error} />}
      <Button small variant="ghost" title={t('vsOff')} onPress={confirmOff} loading={busy} />
    </Card>
  );
}
