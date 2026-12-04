/// <reference types="vite/client" />

interface ImportMetaEnv {
  // Links in answers only go to these domains (ISD-013). Fixed at build time.
  readonly VITE_ALLOWED_LINK_DOMAINS?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
