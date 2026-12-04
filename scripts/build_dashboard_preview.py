"""Build the offline, self-contained preview from the actual shipped card."""
from pathlib import Path
import base64
import re

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "custom_components" / "brewtools_cloud" / "frontend"
DESTINATION = ROOT / "docs" / "preview" / "brewtools-panel-demo.html"

def build() -> Path:
    html = (ROOT / "docs" / "preview" / "index.html").read_text()
    utils = (FRONTEND / "brewtools-card-utils.js").read_text()
    styles = (FRONTEND / "brewtools-panel-styles.js").read_text()
    card = (FRONTEND / "brewtools-panel-card.js").read_text()
    utils = re.sub(r"^export ", "", utils, flags=re.MULTILINE)
    styles = re.sub(r"^export ", "", styles, flags=re.MULTILINE)
    card = re.sub(r'^import\s+[\s\S]*?\s+from\s+"[^"]+";\n', "", card, flags=re.MULTILINE)
    card = re.sub(r"^export ", "", card, flags=re.MULTILINE)
    font = base64.b64encode((FRONTEND / "assets" / "teko-latin-600.woff").read_bytes()).decode()
    card = card.replace(
        'new URL("./assets/teko-latin-600.woff", import.meta.url).href',
        '"data:font/woff;base64,' + font + '"',
    )
    bundle = "\n".join((utils, styles, card))
    html = html.replace(
        'import "../../custom_components/brewtools_cloud/frontend/brewtools-panel-card.js";',
        bundle,
    )
    assert 'from "./' not in html
    assert "import.meta.url" not in html
    licence = (FRONTEND / "assets" / "OFL.txt").read_text()
    html = html.replace("<html lang=\"fr\">", "<!--\nEmbedded Teko font: SIL Open Font License 1.1.\n" + licence.replace("--", "—") + "\n-->\n<html lang=\"fr\">")
    DESTINATION.write_text(html)
    return DESTINATION

if __name__ == "__main__":
    print(build())
