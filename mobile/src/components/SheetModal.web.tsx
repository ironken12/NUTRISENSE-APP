import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { StyleSheet, View } from 'react-native';

/** Where web sheets are drawn: a layer over the app inside DeviceFrame, so on a computer a mother's sheet fills the
 *  phone frame, not the whole browser window. */
export const SHEET_HOST_ID = 'sheet-host';

/** A full-screen sheet on the web, drawn into the sheet layer of DeviceFrame. Escape closes it. */
export function SheetModal({ visible, onClose, children }: { visible: boolean; onClose: () => void; children: React.ReactNode }) {
  useEffect(() => {
    if (!visible) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [visible, onClose]);
  if (!visible) return null;
  return createPortal(
    <View style={[StyleSheet.absoluteFill, { backgroundColor: '#fff', pointerEvents: 'auto' }]} accessibilityViewIsModal>
      {children}
    </View>,
    document.getElementById(SHEET_HOST_ID) ?? document.body,
  );
}
