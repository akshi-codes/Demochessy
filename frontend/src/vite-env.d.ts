/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_WS_URL?: string;
  readonly VITE_ALLOW_DEV_TOOLS?: string;
  readonly VITE_TURNSTILE_SITE_KEY?: string;
  readonly VITE_BMC_URL?: string;
  readonly VITE_UPI_ID?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
