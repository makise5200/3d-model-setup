import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { Game } from "@/game/Game";
import { TitleScreen } from "@/game/TitleScreen";

export const Route = createFileRoute("/")({
  ssr: false,
  head: () => ({
    meta: [
      { title: "Bedroom Walk" },
      { name: "description", content: "Walk around a cosy bedroom as Elise in this small 3D game." },
      { property: "og:title", content: "Bedroom Walk" },
      { property: "og:description", content: "Walk around a cosy bedroom as Elise in this small 3D game." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: Home,
});

function Home() {
  const [playing, setPlaying] = useState(false);
  return playing ? <Game /> : <TitleScreen onPlay={() => setPlaying(true)} />;
}
