/**
 * src/app/backStack.ts
 * Ngăn xếp các lớp phủ đang mở (bảng, hộp thoại, ngăn chat) để nút Back của Android
 * đóng lớp trên cùng trước, thay vì rời trang hoặc thoát ứng dụng.
 */

import { useEffect, useRef } from 'react';

type CloseHandler = () => void;
const stack: Array<{ id: number; close: () => void }> = [];
let nextId = 1;

/** Đóng lớp phủ trên cùng. Trả về false nếu không có lớp nào đang mở. */
export function closeTopOverlay(): boolean {
  const top = stack[stack.length - 1];
  if (!top) return false;
  top.close();
  return true;
}

export function overlayCount(): number {
  return stack.length;
}

/** Đăng ký một lớp phủ: khi `open` là true, nút Back sẽ gọi `onClose`. */
export function useBackClose(open: boolean, onClose: CloseHandler): void {
  const handler = useRef(onClose);
  handler.current = onClose;
  useEffect(() => {
    if (!open) return;
    const id = nextId++;
    stack.push({ id, close: () => handler.current() });
    return () => {
      const i = stack.findIndex((e) => e.id === id);
      if (i >= 0) stack.splice(i, 1);
    };
  }, [open]);
}
