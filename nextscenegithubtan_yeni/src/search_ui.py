import base64
import html
from pathlib import Path
from typing import Optional

import pandas as pd
import streamlit as st

try:
    from src.movie_ratings import normalize_display_title
except ImportError:
    from movie_ratings import normalize_display_title

BASE_DIR = Path(__file__).resolve().parent.parent
CURRENT_DIR = Path(__file__).resolve().parent


@st.cache_data
def arka_plan_base64():
    uzantilar = {".jpg", ".jpeg", ".png", ".webp"}
    aranacak_klasorler = [
        BASE_DIR / "assets",
        CURRENT_DIR / "assets",
        BASE_DIR,
    ]

    secilen_dosya = None
    for klasor in aranacak_klasorler:
        if klasor.exists():
            for oncelik in ["Designer", "bg", "bg1", "3 Tips for Better AI Character Consistency"]:
                for uz in uzantilar:
                    aday = klasor / f"{oncelik}{uz}"
                    if aday.exists():
                        secilen_dosya = aday
                        break
                if secilen_dosya:
                    break

            if not secilen_dosya:
                for dosya in sorted(klasor.iterdir()):
                    if dosya.is_file() and dosya.suffix.lower() in uzantilar:
                        secilen_dosya = dosya
                        break
        if secilen_dosya:
            break

    if not secilen_dosya:
        return None

    uzanti = secilen_dosya.suffix.lower()
    mime_tipleri = {
        ".png": "image/png",
        ".webp": "image/webp",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
    }
    mime = mime_tipleri.get(uzanti, "image/jpeg")
    veri = base64.b64encode(secilen_dosya.read_bytes()).decode("utf-8")
    return f"data:{mime};base64,{veri}"


# Özel tasarım ve sinema temalı CSS stilleri
def stil_uygula():
    bg_uri = arka_plan_base64()

    if bg_uri:
        arka_plan_stili = f"""
            background-image:
                linear-gradient(
                    135deg,
                    rgba(6, 17, 44, 0.54) 0%,
                    rgba(14, 38, 86, 0.48) 50%,
                    rgba(8, 22, 58, 0.56) 100%
                ),
                url("{bg_uri}") !important;
            background-size: 100% 100% !important;
            background-position: center center !important;
            background-repeat: no-repeat !important;
            background-attachment: fixed !important;
        """
    else:
        arka_plan_stili = """
            background: linear-gradient(
                135deg,
                rgba(6, 17, 44, 0.90) 0%,
                rgba(14, 38, 86, 0.85) 50%,
                rgba(8, 22, 58, 0.92) 100%
            ) !important;
        """

    st.markdown(
        f"""<style>
.stApp, [data-testid="stAppViewContainer"] {{
    {arka_plan_stili}
    color: #F0F6FF !important;
}}

[data-testid="stMain"], [data-testid="stAppViewBlockContainer"] {{
    background: transparent !important;
}}

/* Üst barı yarı saydam lacivert yap */
[data-testid="stHeader"] {{
    background: rgba(6, 17, 44, 0.35) !important;
    backdrop-filter: blur(8px);
}}

/* Başlıklar ve genel metinlerin okunabilirliği */
[data-testid="stMain"] h1,
[data-testid="stMain"] h2,
[data-testid="stMain"] h3,
[data-testid="stMain"] p,
[data-testid="stMain"] label,
[data-testid="stMain"] .stMarkdown {{
    color: #F0F6FF !important;
}}

/* Yan menü ve uyarı kutularının koyu arka planda okunabilirliği */
[data-testid="stSidebar"] {{
    background: rgba(6, 17, 44, 0.90) !important;
    border-right: 1px solid rgba(96, 165, 250, 0.25);
}}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label {{
    color: #F0F6FF !important;
}}

[data-testid="stAlert"] {{
    background-color: rgba(11, 29, 68, 0.85) !important;
    border: 1px solid rgba(96, 165, 250, 0.45) !important;
    color: #F0F6FF !important;
}}

h1 {{
    text-shadow: 0 4px 18px rgba(0, 180, 255, 0.45);
    letter-spacing: 0.5px;
}}

/* ================= DEĞİŞTİRİLEN KISIM: KOYU LACİVERT BUTONLAR ================= */
.stButton > button {{
    background: #0F295C !important;
    color: #FFFFFF !important;
    border: 2px solid rgba(96, 165, 250, 0.75) !important;
    border-radius: 999px !important;
    padding: 0.65rem 1.4rem !important;
    font-weight: 700 !important;
    font-size: 0.95rem !important;
    letter-spacing: 0.3px;
    box-shadow: 0 6px 20px rgba(6, 17, 44, 0.65) !important;
    transition: all 0.25s ease-in-out;
}}

.stButton > button p {{
    color: #FFFFFF !important;
    font-weight: 700 !important;
}}

.stButton > button:hover {{
    background: #173A7A !important;
    border-color: #93C5FD !important;
    transform: translateY(-3px) scale(1.03);
    box-shadow: 0 10px 26px rgba(15, 41, 92, 0.75) !important;
}}

.stButton > button:active {{
    transform: translateY(0px) scale(0.98);
}}

.stButton > button[kind="primary"],
[data-testid="stBaseButton-primary"] {{
    background: linear-gradient(135deg, #2563EB 0%, #0EA5E9 100%) !important;
    border: 2px solid #BAE6FD !important;
    color: #FFFFFF !important;
    box-shadow: 0 6px 22px rgba(14, 165, 233, 0.45) !important;
}}

/* 5 yıldızlı oy verme butonları (tıklanabilir yıldız görünümü) */
.stButton > button[data-testid="stBaseButton-tertiary"] {{
    background: rgba(15, 41, 92, 0.45) !important;
    border: 1px solid rgba(250, 204, 21, 0.35) !important;
    border-radius: 10px !important;
    padding: 0.15rem 0.45rem !important;
    min-height: 0 !important;
    box-shadow: none !important;
    transition: transform 0.15s ease, border-color 0.15s ease;
}}

.stButton > button[data-testid="stBaseButton-tertiary"] p {{
    color: #FACC15 !important;
    font-size: 1.9rem !important;
    line-height: 1.2 !important;
}}

.stButton > button[data-testid="stBaseButton-tertiary"]:hover {{
    background: rgba(23, 58, 122, 0.75) !important;
    border-color: #FACC15 !important;
    transform: scale(1.15);
    box-shadow: 0 0 12px rgba(250, 204, 21, 0.35) !important;
}}

/* Giriş / Kayıt formları ve sekmeler */
[data-testid="stForm"] {{
    background: rgba(11, 29, 68, 0.78) !important;
    border: 1.5px solid rgba(96, 165, 250, 0.45) !important;
    border-radius: 16px !important;
    padding: 1.25rem !important;
    backdrop-filter: blur(8px);
}}

[data-testid="stTabs"] button p {{
    color: #E2E8F0 !important;
    font-weight: 600 !important;
}}

[data-testid="stTextInput"] input {{
    background-color: rgba(12, 31, 74, 0.90) !important;
    color: #FFFFFF !important;
    border: 1.5px solid rgba(56, 189, 248, 0.65) !important;
    border-radius: 10px !important;
}}
/* ============================================================================ */

/* "Film adı giriniz" yazısı ve arama kutusu */
[data-testid="stSelectbox"] label p {{
    font-size: 1.35rem !important;
    font-weight: 700 !important;
    color: #7DD3FC !important;
    margin-bottom: 0.4rem !important;
}}

[data-baseweb="select"] > div {{
    background-color: rgba(12, 31, 74, 0.88) !important;
    border: 2px solid rgba(56, 189, 248, 0.75) !important;
    border-radius: 16px !important;
    min-height: 58px !important;
    font-size: 1.15rem !important;
    padding: 0.3rem 0.6rem !important;
    color: #FFFFFF !important;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
}}

[data-baseweb="select"] input,
[data-baseweb="select"] span {{
    font-size: 1.12rem !important;
    color: #FFFFFF !important;
}}

/* "Seçilen Film" kutusu */
.secilen-baslik {{
    font-size: 0.9rem !important;
    font-weight: 600;
    color: #93C5FD !important;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    margin-bottom: 0.35rem;
}}

.film-karti {{
    max-width: 430px;
    background: rgba(11, 29, 68, 0.82);
    border: 1.5px solid rgba(96, 165, 250, 0.45);
    border-radius: 12px;
    padding: 0.7rem 1rem;
    backdrop-filter: blur(8px);
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.4);
    margin-top: 0.25rem;
}}

.secilen-film-adi {{
    font-size: 0.98rem !important;
    font-weight: 700;
    color: #38BDF8 !important;
    margin: 0 0 0.25rem 0;
}}

.secilen-film-detay {{
    font-size: 0.82rem !important;
    color: #E2E8F0 !important;
    margin: 0.15rem 0;
}}
</style>""",
        unsafe_allow_html=True,
    )


# Google tarzı canlı otomatik tamamlamalı film arama bileşeni
_GOOGLE_SEARCH_HTML = """
<div class="ns-gsearch-root" id="ns-gsearch-root">
  <div class="ns-gsearch-shell" id="ns-gsearch-shell">
    <div class="ns-gsearch-bar" id="ns-gsearch-bar">
      <span class="ns-gsearch-icon" aria-hidden="true">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
          <circle cx="11" cy="11" r="7.5"></circle>
          <line x1="20.5" y1="20.5" x2="16.35" y2="16.35"></line>
        </svg>
      </span>
      <input
        type="text"
        id="ns-gsearch-input"
        class="ns-gsearch-input"
        autocomplete="off"
        spellcheck="false"
        placeholder="Film ara... (örn: Interstellar, Matrix, Toy Story)"
        aria-label="Film ara"
      />
      <button
        type="button"
        id="ns-gsearch-clear"
        class="ns-gsearch-clear"
        title="Temizle"
        aria-label="Aramayı temizle"
      >&times;</button>
    </div>
    <div class="ns-gsearch-dropdown" id="ns-gsearch-dropdown" role="listbox"></div>
  </div>
</div>
"""

_GOOGLE_SEARCH_CSS = """
.ns-gsearch-root {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  width: 100%;
  max-width: 720px;
  margin: 0.25rem auto 0.65rem auto;
  box-sizing: border-box;
}

.ns-gsearch-shell {
  width: 100%;
  background: rgba(11, 29, 68, 0.94);
  border: 1.5px solid rgba(96, 165, 250, 0.55);
  border-radius: 28px;
  box-shadow: 0 6px 22px rgba(3, 10, 28, 0.45);
  transition: border-color 0.18s ease, box-shadow 0.18s ease, background 0.18s ease;
  overflow: hidden;
  box-sizing: border-box;
}

.ns-gsearch-shell:hover,
.ns-gsearch-shell.is-focused {
  background: rgba(14, 36, 84, 0.98);
  border-color: #38BDF8;
  box-shadow: 0 10px 30px rgba(14, 165, 233, 0.28);
}

.ns-gsearch-shell.is-open {
  border-radius: 24px;
}

.ns-gsearch-bar {
  display: flex;
  align-items: center;
  padding: 0 18px;
  min-height: 52px;
  gap: 12px;
}

.ns-gsearch-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #93C5FD;
  flex-shrink: 0;
}

.ns-gsearch-input {
  flex: 1;
  width: 100%;
  border: none;
  outline: none;
  background: transparent;
  color: #F8FAFC;
  font-size: 1.05rem;
  line-height: 1.4;
  padding: 12px 0;
}

.ns-gsearch-input::placeholder {
  color: rgba(186, 230, 253, 0.6);
}

.ns-gsearch-clear {
  display: none;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: none;
  border-radius: 50%;
  background: rgba(148, 163, 184, 0.18);
  color: #CBD5E1;
  font-size: 1.2rem;
  line-height: 1;
  cursor: pointer;
  flex-shrink: 0;
  transition: background 0.15s ease, color 0.15s ease;
}

.ns-gsearch-clear.visible {
  display: inline-flex;
}

.ns-gsearch-clear:hover {
  background: rgba(56, 189, 248, 0.28);
  color: #FFFFFF;
}

.ns-gsearch-dropdown {
  display: none;
  border-top: 1px solid rgba(148, 163, 184, 0.22);
  padding: 6px 0 10px 0;
}

.ns-gsearch-shell.is-open .ns-gsearch-dropdown {
  display: block;
}

.ns-gsearch-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 20px;
  cursor: pointer;
  color: #E2E8F0;
  font-size: 0.98rem;
  transition: background 0.1s ease;
}

.ns-gsearch-item:hover,
.ns-gsearch-item.is-active {
  background: rgba(56, 189, 248, 0.18);
  color: #FFFFFF;
}

.ns-gsearch-item-left {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  flex: 1;
}

.ns-gsearch-item-icon {
  color: rgba(147, 197, 253, 0.72);
  flex-shrink: 0;
  display: inline-flex;
}

.ns-gsearch-item-title {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ns-gsearch-match {
  color: #7DD3FC;
  font-weight: 700;
}

.ns-gsearch-year {
  font-size: 0.82rem;
  color: #93C5FD;
  background: rgba(30, 58, 138, 0.65);
  border: 1px solid rgba(96, 165, 250, 0.3);
  border-radius: 999px;
  padding: 2px 9px;
  flex-shrink: 0;
}

.ns-gsearch-empty {
  padding: 12px 20px;
  color: rgba(203, 213, 225, 0.75);
  font-size: 0.94rem;
}
"""

_GOOGLE_SEARCH_JS = r"""
export default function(component) {
  const { data, setStateValue, setTriggerValue, parentElement } = component;

  const root = parentElement.querySelector("#ns-gsearch-root");
  const shell = parentElement.querySelector("#ns-gsearch-shell");
  const input = parentElement.querySelector("#ns-gsearch-input");
  const clearBtn = parentElement.querySelector("#ns-gsearch-clear");
  const dropdown = parentElement.querySelector("#ns-gsearch-dropdown");

  if (!root || !shell || !input || !clearBtn || !dropdown) {
    return;
  }

  const rawItems = (data && Array.isArray(data.items)) ? data.items : [];
  const maxSuggestions = (data && data.max_suggestions) ? Number(data.max_suggestions) : 8;
  const placeholder = (data && data.placeholder) ? String(data.placeholder) : "";
  const selectedId = (data && data.selected_id != null) ? Number(data.selected_id) : null;
  const selectedTitle = (data && data.selected_title) ? String(data.selected_title) : "";

  if (placeholder) {
    input.placeholder = placeholder;
  }

  // Precompute lowercase searchable fields once per dataset size
  const firstId = rawItems.length > 0 ? rawItems[0][0] : null;
  if (!root._indexed || root._lastItemsLen !== rawItems.length || root._lastFirstId !== firstId) {
    root._lastItemsLen = rawItems.length;
    root._lastFirstId = firstId;
    root._indexed = rawItems.map((entry) => {
      const id = Number(entry[0]);
      const rawTitle = String(entry[1] || "");
      const displayTitle = String(entry[2] || rawTitle);
      const year = entry[3] != null ? String(entry[3]) : "";
      const pop = Number(entry[4] || 0);
      return {
        id,
        rawTitle,
        displayTitle,
        year,
        pop,
        rawLower: rawTitle.toLowerCase(),
        dispLower: displayTitle.toLowerCase(),
      };
    });
  }

  function isInputFocused() {
    const rootNode = parentElement.getRootNode ? parentElement.getRootNode() : document;
    return rootNode && rootNode.activeElement === input;
  }

  // Sync external selection into input when user isn't actively typing
  if (root._lastSyncedId !== selectedId) {
    root._lastSyncedId = selectedId;
    if (!isInputFocused() && selectedTitle) {
      input.value = selectedTitle;
    } else if (selectedId == null && !isInputFocused() && !root._userCleared) {
      input.value = "";
    }
  }

  let currentMatches = [];
  let activeIndex = -1;

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function highlightMatch(text, query) {
    const lowerText = text.toLowerCase();
    const lowerQuery = query.toLowerCase();
    const idx = lowerText.indexOf(lowerQuery);
    if (idx === -1 || !lowerQuery) {
      return escapeHtml(text);
    }
    const before = escapeHtml(text.slice(0, idx));
    const match = escapeHtml(text.slice(idx, idx + query.length));
    const after = escapeHtml(text.slice(idx + query.length));
    return before + '<span class="ns-gsearch-match">' + match + "</span>" + after;
  }

  function updateClearVisibility() {
    if (input.value.trim().length > 0) {
      clearBtn.classList.add("visible");
    } else {
      clearBtn.classList.remove("visible");
    }
  }

  function closeDropdown() {
    shell.classList.remove("is-open");
    activeIndex = -1;
  }

  function findSuggestions(query) {
    const q = query.trim().toLowerCase();
    if (!q) return [];

    const indexed = root._indexed || [];
    const tier0 = [];
    const tier1 = [];
    const tier2 = [];
    const escaped = q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const wordBoundary = new RegExp("(?:^|[\\s:\\-\\(\\)\\/])" + escaped);

    for (let i = 0; i < indexed.length; i++) {
      const item = indexed[i];
      if (item.dispLower.startsWith(q) || item.rawLower.startsWith(q)) {
        tier0.push(item);
      } else if (wordBoundary.test(item.dispLower) || wordBoundary.test(item.rawLower)) {
        tier1.push(item);
      } else if (item.dispLower.includes(q) || item.rawLower.includes(q)) {
        tier2.push(item);
      }
    }

    const cmp = (a, b) => {
      if (b.pop !== a.pop) return b.pop - a.pop;
      return a.dispLower < b.dispLower ? -1 : (a.dispLower > b.dispLower ? 1 : 0);
    };

    tier0.sort(cmp);
    if (tier0.length >= maxSuggestions) return tier0.slice(0, maxSuggestions);

    tier1.sort(cmp);
    const merged = tier0.concat(tier1);
    if (merged.length >= maxSuggestions) return merged.slice(0, maxSuggestions);

    tier2.sort(cmp);
    return merged.concat(tier2).slice(0, maxSuggestions);
  }

  function selectMovie(item) {
    input.value = item.displayTitle;
    root._lastSyncedId = item.id;
    root._userCleared = false;
    updateClearVisibility();
    closeDropdown();
    setStateValue("selected_movie_id", item.id);
    setTriggerValue("picked", item.id);
  }

  function renderDropdown(query) {
    const q = query.trim();
    if (!q) {
      currentMatches = [];
      dropdown.innerHTML = "";
      closeDropdown();
      return;
    }

    currentMatches = findSuggestions(q);
    activeIndex = -1;
    dropdown.innerHTML = "";

    if (currentMatches.length === 0) {
      const emptyEl = document.createElement("div");
      emptyEl.className = "ns-gsearch-empty";
      emptyEl.textContent = '"' + q + '" ile eşleşen film bulunamadı.';
      dropdown.appendChild(emptyEl);
      shell.classList.add("is-open");
      return;
    }

    const searchIconSvg =
      '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' +
      '<circle cx="11" cy="11" r="7.5"></circle>' +
      '<line x1="20.5" y1="20.5" x2="16.35" y2="16.35"></line>' +
      "</svg>";

    currentMatches.forEach((item, idx) => {
      const row = document.createElement("div");
      row.className = "ns-gsearch-item";
      row.setAttribute("role", "option");
      row.dataset.index = String(idx);

      const titleHtml = highlightMatch(item.displayTitle, q);
      const yearHtml = item.year ? '<span class="ns-gsearch-year">' + escapeHtml(item.year) + "</span>" : "";

      row.innerHTML =
        '<div class="ns-gsearch-item-left">' +
        '<span class="ns-gsearch-item-icon">' + searchIconSvg + "</span>" +
        '<span class="ns-gsearch-item-title">' + titleHtml + "</span>" +
        "</div>" +
        yearHtml;

      row.onmousedown = (e) => {
        e.preventDefault();
        selectMovie(item);
      };

      row.onmouseenter = () => {
        activeIndex = idx;
        syncActiveClass();
      };

      dropdown.appendChild(row);
    });

    shell.classList.add("is-open");
  }

  function syncActiveClass() {
    const rows = dropdown.querySelectorAll(".ns-gsearch-item");
    rows.forEach((el, idx) => {
      if (idx === activeIndex) {
        el.classList.add("is-active");
      } else {
        el.classList.remove("is-active");
      }
    });
  }

  input.onfocus = () => {
    shell.classList.add("is-focused");
    if (input.value.trim().length > 0) {
      renderDropdown(input.value);
    }
  };

  input.onblur = () => {
    shell.classList.remove("is-focused");
    closeDropdown();
  };

  input.oninput = () => {
    root._userCleared = input.value.trim().length === 0;
    updateClearVisibility();
    renderDropdown(input.value);
  };

  input.onkeydown = (e) => {
    if (e.key === "ArrowDown") {
      if (currentMatches.length > 0) {
        e.preventDefault();
        activeIndex = (activeIndex + 1) % currentMatches.length;
        syncActiveClass();
      }
    } else if (e.key === "ArrowUp") {
      if (currentMatches.length > 0) {
        e.preventDefault();
        activeIndex = (activeIndex - 1 + currentMatches.length) % currentMatches.length;
        syncActiveClass();
      }
    } else if (e.key === "Enter") {
      if (currentMatches.length > 0) {
        e.preventDefault();
        const chosen = activeIndex >= 0 ? currentMatches[activeIndex] : currentMatches[0];
        selectMovie(chosen);
      }
    } else if (e.key === "Escape") {
      closeDropdown();
    }
  };

  clearBtn.onmousedown = (e) => {
    e.preventDefault();
    input.value = "";
    root._userCleared = true;
    root._lastSyncedId = null;
    updateClearVisibility();
    closeDropdown();
    setStateValue("selected_movie_id", null);
    input.focus();
  };

  updateClearVisibility();
}
"""

_GOOGLE_SEARCH_COMPONENT_NAME = "nextscene_google_movie_search"


def _get_google_search_component():
    """Return the registered v2 component when running in a real Streamlit runtime."""
    try:
        from streamlit.components.v2 import get_bidi_component_manager
        from streamlit.components.v2.component_manager import BidiComponentManager

        manager = get_bidi_component_manager()
        if not isinstance(manager, BidiComponentManager):
            return None

        cached = getattr(manager, "_nextscene_google_search_callable", None)
        if cached is None:
            cached = st.components.v2.component(
                _GOOGLE_SEARCH_COMPONENT_NAME,
                html=_GOOGLE_SEARCH_HTML,
                css=_GOOGLE_SEARCH_CSS,
                js=_GOOGLE_SEARCH_JS,
            )
            setattr(manager, "_nextscene_google_search_callable", cached)
        return cached
    except Exception:
        return None


def build_search_index(
    movies_df: pd.DataFrame,
    ratings_stats: Optional[pd.DataFrame] = None,
) -> list[list]:
    """Prepare a compact JSON-serializable list of movies for instant client-side autocomplete."""
    if movies_df is None or movies_df.empty:
        return []

    popularity: dict[int, int] = {}
    if ratings_stats is not None and not ratings_stats.empty:
        popularity = {
            int(mid): int(cnt)
            for mid, cnt in zip(ratings_stats["movieId"], ratings_stats["rating_count"])
        }

    duplicated = movies_df["title"].duplicated(keep=False)
    items: list[list] = []
    for mid, title, year, is_dup in zip(
        movies_df["movieId"], movies_df["title"], movies_df["year"], duplicated
    ):
        mid_int = int(mid)
        raw_title = str(title)
        display_title = normalize_display_title(raw_title)
        if is_dup:
            display_title = f"{display_title} [ID: {mid_int}]"
        year_str = str(int(year)) if pd.notna(year) else ""
        items.append([mid_int, raw_title, display_title, year_str, popularity.get(mid_int, 0)])

    return items


def render_google_movie_search(
    search_index: list[list],
    selected_id: Optional[int] = None,
    selected_title: str = "",
    placeholder: str = "Film ara... (örn: Interstellar, Matrix, Toy Story)",
    max_suggestions: int = 8,
    key: str = "google_movie_search",
) -> tuple[Optional[int], bool]:
    """Render a Google-style live autocomplete search bar.

    Returns (selected_movie_id, was_just_picked).
    """
    comp = _get_google_search_component()
    if comp is None:
        labels = {int(row[0]): str(row[2]) for row in search_index}
        options = list(labels.keys())
        default_idx = options.index(int(selected_id)) if selected_id in labels else None
        chosen = st.selectbox(
            "🔍 Film Ara",
            options=options,
            index=default_idx,
            format_func=lambda mid: labels[mid],
            placeholder=placeholder,
            key=f"{key}_fallback",
            label_visibility="collapsed",
        )
        was_picked = chosen is not None and chosen != selected_id
        return (int(chosen) if chosen is not None else None), was_picked

    result = comp(
        key=key,
        data={
            "items": search_index,
            "max_suggestions": int(max_suggestions),
            "placeholder": placeholder,
            "selected_id": int(selected_id) if selected_id is not None else None,
            "selected_title": selected_title,
        },
        default={"selected_movie_id": int(selected_id) if selected_id is not None else None},
        height="content",
        width="stretch",
        on_selected_movie_id_change=lambda: None,
        on_picked_change=lambda: None,
    )

    picked_id = result.get("picked")
    state_id = result.get("selected_movie_id")

    if picked_id is not None:
        return int(picked_id), True
    if state_id is not None:
        return int(state_id), False
    return None, False


# Örnek film butonuna basıldığında çalışır
def film_sec(movie_id):
    st.session_state["movie_search"] = movie_id


# Film arama arayüzü
def render_search(movies, ratings_stats: Optional[pd.DataFrame] = None):
    stil_uygula()

    st.header("Film Arama")
    st.write("Sevdiğiniz bir filmi arayın veya aşağıdaki popüler filmlerden birini seçin.")

    if movies is None or movies.empty:
        st.warning("Gösterilecek film bulunamadı.")
        return None

    # Örnek filmler
    ornek_filmler = [
        "Interstellar (2014)",
        "Inception (2010)",
        "Toy Story (1995)"
    ]

    st.write("Örnek filmler:")

    sutunlar = st.columns(3)

    for i, title in enumerate(ornek_filmler):
        sonuc = movies[movies["title"] == title]

        if not sonuc.empty:
            movie_id = int(sonuc.iloc[0]["movieId"])

            sutunlar[i].button(
                f"🎬 {title}",
                key=f"ornek_film_{movie_id}",
                on_click=film_sec,
                args=(movie_id,),
                use_container_width=True
            )

    search_index = build_search_index(movies, ratings_stats)
    valid_titles = {int(row[0]): str(row[2]) for row in search_index}

    current_id = st.session_state.get("movie_search")
    if current_id is not None and current_id not in valid_titles:
        current_id = None
        st.session_state["movie_search"] = None

    # Google tarzı canlı otomatik tamamlamalı arama çubuğu
    secilen_id, _ = render_google_movie_search(
        search_index=search_index,
        selected_id=current_id,
        selected_title=valid_titles.get(current_id, "") if current_id is not None else "",
        placeholder="Film ara... (örn: Interstellar, Matrix, Toy Story)",
        key="movie_search_google",
    )
    if secilen_id is not None:
        st.session_state["movie_search"] = secilen_id
    else:
        secilen_id = st.session_state.get("movie_search")

    # Henüz film seçilmediyse
    if secilen_id is None:
        st.info("Lütfen bir film seçiniz.")
        return None

    # Seçilen filmin bilgilerini bul
    film = movies[
        movies["movieId"] == secilen_id
    ].iloc[0]

    st.divider()

    st.markdown('<div class="secilen-baslik">Seçilen Film</div>', unsafe_allow_html=True)

    film_adi = html.escape(str(film.get("name") or film.get("title", "")))
    yil_degeri = film.get("year")
    film_yili = int(yil_degeri) if pd.notna(yil_degeri) else "Bilinmiyor"
    turler = film.get("genres", "")
    if isinstance(turler, (list, tuple)):
        turler_metni = ", ".join(str(g) for g in turler)
    else:
        turler_metni = str(turler).replace("|", ", ")
    turler_metni = html.escape(turler_metni)

    st.markdown(
        f"""<div class="film-karti">
<div class="secilen-film-adi">🎥 {film_adi}</div>
<p class="secilen-film-detay"><strong>📅 Yapım Yılı:</strong> {film_yili}</p>
<p class="secilen-film-detay"><strong>🎭 Film Türleri:</strong> {turler_metni}</p>
</div>""",
        unsafe_allow_html=True,
    )

    # Film bilgilerini döndür
    return film.to_dict()


# Arayüzü tek başına test etmek için
if __name__ == "__main__":
    st.set_page_config(
        page_title="NextScene",
        page_icon="🎬",
        layout="centered"
    )

    st.title("🎬 NextScene")

    movies = pd.read_pickle(
        BASE_DIR / "data" / "movies_processed.pkl"
    )

    render_search(movies)