<!-- LOVABLE:BEGIN -->
> [!IMPORTANT]
> This project is connected to [Lovable](https://lovable.dev). Avoid rewriting
> published git history — force pushing, or rebasing/amending/squashing commits
> that are already pushed — as it rewrites history on Lovable's side and the
> user will likely lose their project history.
>
> Commits you push to the connected branch sync back to Lovable and show up in
> the editor, so keep the branch in a working state.

## What Lovable manages

Rules outside this block are the project's own. Change the pieces below in
Lovable, not by hand. With the [Lovable MCP](https://mcp.lovable.dev)
connected, `send_message` asks Lovable to do it; otherwise ask the user to
use the editor.

- **Database.** Do not add or edit `supabase/migrations/` or `drizzle/`.
  Ask Lovable to change the schema.
- **Generated files.** Do not edit a file whose header says it is automatically
  generated.
- **AI gateway.** Keep model calls on Lovable's gateway, and keep
  `LOVABLE_API_KEY` out of browser code.
- **Connectors.** Lovable provides native connectors. `list_connectors` shows
  which are enabled; `get_connector_setup_url` only returns the dashboard link. When a
  connector is enabled, calls go through the connector gateway and need
  `LOVABLE_API_KEY`. When Lovable does not provide one, users can bring their
  own key and store it in Secrets.
- **Secrets.** Lovable manages them. Do not put secret values in the repo.
<!-- LOVABLE:END -->

## Game

- The game is built on three.js with the `3d-game` skill. Before any change to the game, its rendering or its performance, small fixes included, read that skill when it is in your skill list. Why: flicker, freezes and lag in a three.js scene have causes that the obvious fix misses.
- Movement and collision rules live in `src/game/sim/` as plain TypeScript (no React or three.js); `src/game/Game.tsx` only draws them. Why: the rules stay unit-testable.
- Each room has its own walkable grid in `src/game/sim/` (`roomGrid.json` for the bedroom, `livingRoomGrid.json`, `washroomGrid.json`, `storeGrid.json`), baked offline from its room model with `scripts/bake_room_grid.py` (`--inside` for a room with open doorways, `--floor` when its floor is not at 0); re-bake it when that room model changes. Player x/z are in the current room's own coordinates, and doors (`sim/door.ts`) move her between rooms. Why: the grid and the drawn room must agree.
- Every model, cutscene and picture the game loads is a plain file under `public/` (`public/models`, `public/outfits`, `public/title`), listed once in `src/game/assets.ts`; do not move them to CDN asset pointers (`.asset.json`) or any other storage. Keep each file under 10 MB (store model textures as WebP), and bump the file's `?v=` in `assets.ts` when its contents change. Why: the user wants the repository to be complete on its own, so a ZIP of it or an import into Lovable runs with no manual set-up.
