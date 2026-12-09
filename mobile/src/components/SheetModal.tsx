import React from 'react';
import { Modal } from 'react-native';

/** A full-screen sheet. On phones this is the native Modal; the web version is SheetModal.web.tsx. */
export function SheetModal({ visible, onClose, children }: { visible: boolean; onClose: () => void; children: React.ReactNode }) {
  return (
    <Modal visible={visible} animationType="slide" onRequestClose={onClose}>
      {children}
    </Modal>
  );
}
