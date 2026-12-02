import type { WhatsappDaVitrine } from "@/lib/vitrine/tipos";

/** O link do WhatsApp chega pronto da API (VEN-26): a página não monta mensagem nem número. O toque não grava nada. */
export function IconeWhatsapp() {
  return (
    <svg className="wl-i" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M21 11.5a8.5 8.5 0 0 1-12.6 7.4L3 20.5l1.7-5A8.5 8.5 0 1 1 21 11.5z" />
    </svg>
  );
}

export function BotaoWhatsapp({ whatsapp, variante = "marca", pequeno }: { whatsapp: WhatsappDaVitrine; variante?: "marca" | "suave"; pequeno?: boolean }) {
  // Só https: o link vem da API, mas um esquema estranho nunca vira href.
  if (!whatsapp.link.startsWith("https://")) return null;
  return (
    <a className={`btn btn--${variante}${pequeno ? " btn--sm" : ""}`} href={whatsapp.link} target="_blank" rel="noopener noreferrer">
      <IconeWhatsapp />
      {whatsapp.rotulo}
    </a>
  );
}
