import { readFileSync } from "node:fs";

const { version } = JSON.parse(readFileSync(new URL("package.json", import.meta.url)));

/**
 * The extension's manifest. Its addresses are absolute because Owlbear Rodeo
 * resolves relative ones against the site's root, not the manifest's folder.
 */
export function manifest(home) {
  return {
    name: "Grimoire Library",
    version,
    manifest_version: 1,
    author: "Grimoire Codex",
    homepage_url:
      "https://github.com/grimoire-codex/community-add-ons/tree/main/integrations/grimoire-owlbear",
    icon: `${home}/logo.svg`,
    description: "Browse your self-hosted Grimoire library, and add its maps and tokens to the scene.",
    action: {
      title: "Grimoire",
      icon: `${home}/icon.svg`,
      popover: `${home}/index.html`,
      height: 640,
      width: 440,
    },
  };
}
