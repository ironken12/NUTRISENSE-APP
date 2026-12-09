// react-dom ships without types here; the web build only uses createPortal (components/SheetModal.web.tsx).
declare module 'react-dom' {
  import type { ReactNode, ReactPortal } from 'react';
  export function createPortal(children: ReactNode, container: Element | DocumentFragment): ReactPortal;
}
