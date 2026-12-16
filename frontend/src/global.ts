import type messages from "../messages/vi.json";

// Kiểu chặt cho khóa dịch của next-intl (thiếu khóa ⇒ lỗi khi build).
declare module "next-intl" {
  interface AppConfig {
    Messages: typeof messages;
  }
}
