/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  readonly VITE_PRODUCT_NAME?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

declare global {
  interface Window {
    celronDesktop?: {
      pickFile?: () => Promise<{
        filePath: string;
        size: number;
        name: string;
      } | null>;
    };
  }
}
