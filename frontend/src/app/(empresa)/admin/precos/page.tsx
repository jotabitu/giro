import type { Metadata } from "next";
import { TelaDeExtras } from "@/components/extras/TelaDeExtras";

export const metadata: Metadata = { title: "Extras" };

export default function Extras() {
  return <TelaDeExtras />;
}
