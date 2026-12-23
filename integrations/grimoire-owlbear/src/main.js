import OBR from "@owlbear-rodeo/sdk";

import { Browser } from "./browser.js";
import { hint } from "./dom.js";
import { t } from "./strings.js";

const root = document.querySelector("#app");

/** Take on Owlbear Rodeo's colours. */
function applyTheme({ mode, primary, background, text }) {
  const { style } = document.documentElement;
  style.colorScheme = mode.toLowerCase();
  style.setProperty("--paper", background.paper);
  style.setProperty("--text", text.primary);
  style.setProperty("--muted", text.secondary);
  style.setProperty("--primary", primary.main);
  style.setProperty("--on-primary", primary.contrastText);
}

/** Only GMs get the library; the role can change while the page is open. */
function showFor(role) {
  if (role === "GM") new Browser(root);
  else root.replaceChildren(hint(t("GmOnly")));
}

if (OBR.isAvailable) {
  OBR.onReady(async () => {
    OBR.theme.getTheme().then(applyTheme);
    OBR.theme.onChange(applyTheme);
    let role = await OBR.player.getRole();
    showFor(role);
    OBR.player.onChange((player) => {
      if (player.role === role) return;
      role = player.role;
      showFor(role);
    });
  });
} else {
  root.replaceChildren(hint(t("Outside")));
}
