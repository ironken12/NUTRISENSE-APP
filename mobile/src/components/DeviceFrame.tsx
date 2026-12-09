import React from 'react';
import { Platform, StyleSheet, useWindowDimensions, View, type ViewStyle } from 'react-native';

import { useAuth } from '../lib/auth';
import type { Role } from '../lib/types';

/** Roles whose app is a phone app (mothers and Kader use it on their phones). Health office, doctor and admin get
 *  the full-width website layout of the dashboard. */
const PHONE_ROLES: Role[] = ['caregiver', 'kader'];
const PHONE_W = 390;
const PHONE_H = 844;
const BEZEL = 12;
/** Below this window width the browser is already phone-sized, so no frame is drawn. */
const MIN_FRAMED_WIDTH = 700;

/** On a computer browser, shows a mother's or Kader's app inside a phone-shaped frame in the middle of the screen, so
 *  it looks as it does on their phone without shrinking the browser window. On phones, in the native app and for
 *  oversight roles nothing changes. Full-screen sheets on the web are drawn in a layer at the end of the frame. The element tree is the same in every case (only styles change), so logging in
 *  or out never remounts the app or loses the screen it is on. */
export function DeviceFrame({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const { width, height } = useWindowDimensions();
  const framed = Platform.OS === 'web' && !!user && PHONE_ROLES.includes(user.role) && width >= MIN_FRAMED_WIDTH;
  const h = Math.min(PHONE_H, height - 40);
  const outer: ViewStyle = framed
    ? { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: '#E7E3F6' }
    : { flex: 1 };
  const phone: ViewStyle = framed
    ? {
        width: PHONE_W + BEZEL * 2,
        height: h,
        borderWidth: BEZEL,
        borderColor: '#1E1B2E',
        borderRadius: 52,
        overflow: 'hidden',
        backgroundColor: '#fff',
        boxShadow: '0 30px 60px rgba(40, 30, 90, 0.25), 0 8px 18px rgba(40, 30, 90, 0.18)',
      }
    : { flex: 1 };
  return (
    <View style={outer} testID={framed ? 'device-frame' : undefined}>
      <View style={phone}>
        {children}
        {/* Layer for full-screen sheets on the web (SheetModal.web.tsx): they cover the phone, not the browser. */}
        {Platform.OS === 'web' ? <View nativeID="sheet-host" pointerEvents="box-none" style={[StyleSheet.absoluteFill, { zIndex: 1000 }]} /> : null}
      </View>
    </View>
  );
}
