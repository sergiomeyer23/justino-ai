// Segurança: o app só roda neste computador (127.0.0.1). Sem CDN, sem fontes externas, sem telemetria.
// CSP estática: o Next.js injeta scripts inline para hidratar a página, então 'unsafe-inline' em script-src é necessário
// sem nonce por requisição (nonce exigiria renderização 100% dinâmica). Mitigação: todo texto do acervo e do modelo é
// renderizado como TEXTO (nunca como HTML), e connect-src/form-action/frame-ancestors ficam em 'self'/'none'.
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${process.env.NODE_ENV === "production" ? "" : " 'unsafe-eval'"}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data:",
  "font-src 'self'",
  "connect-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

/** @type {import('next').NextConfig} */
const nextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Content-Security-Policy", value: csp },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
          { key: "Cache-Control", value: "no-store" },
        ],
      },
    ];
  },
};
export default nextConfig;
