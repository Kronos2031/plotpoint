"""Design tokens from the PlotPoint Design System artboard, plus the app's CSS.

Streamlit's theme (``.streamlit/config.toml``) sets the global colours and
fonts; this CSS adds the scientific-workstation density (compact toolbar,
panel backgrounds, 24 px controls, fixed status bar). Elements are targeted
through the ``st-key-<key>`` class that Streamlit adds to keyed containers
and widgets.
"""

from __future__ import annotations

# Primary
BLUE_700 = "#2B5797"
BLUE_500 = "#3574C4"
BLUE_100 = "#DDE5F0"
# Chrome & neutrals
CHARCOAL = "#1C1E21"
ICON_GREY = "#4A4D52"
LABEL = "#6B6E75"
MUTED = "#8A8D93"
BORDER = "#C8CACF"
DIVIDER = "#DCDEE2"
TABLE_HEADER = "#EDEEF0"
TOOLBAR_BG = "#F0F1F2"
PANEL_BG = "#F5F5F6"
CANVAS_BG = "#D2D4D8"
CANVAS_BORDER = "#A0A3A9"
FRAME_BG = "#E8E9EB"
STATUS_BG = "#E0E1E4"
# Semantic
CALIBRATION = "#D97706"
CALIBRATION_DARK = "#B45309"
CALIBRATION_BG = "#FEF3C7"
CALIBRATION_BORDER = "#F59E0B"
SUCCESS = "#27AE60"
ERROR = "#C0392B"

FONT_SANS = "'IBM Plex Sans', system-ui, sans-serif"
FONT_MONO = "'JetBrains Mono', ui-monospace, monospace"


# Layout constants (Design System artboard, section 3)
MENU_H, TOOLBAR_H, STATUS_H = 28, 32, 22
EXPLORER_W, INSPECTOR_W = 200, 232


def app_css(dataset_colours: dict[int, str], tab_colours: list[str]) -> str:
    """Full stylesheet. ``dataset_colours`` maps dataset id -> colour for the explorer dots;
    ``tab_colours`` gives the colour of each data-table tab in order."""
    dots = "\n".join(
        f".st-key-dsbtn_{ds_id} button p::before {{ background: {colour}; }}"
        for ds_id, colour in dataset_colours.items()
    )
    tabs = "\n".join(
        f".st-key-table_tabs button:nth-of-type({i + 1}) p::before {{ background: {colour}; }}"
        for i, colour in enumerate(tab_colours)
    )
    chrome = MENU_H + TOOLBAR_H + 2
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

/* ---------- frame: hide Streamlit chrome, remove page padding ---------- */
[data-testid="stHeader"], [data-testid="stDecoration"], [data-testid="stToolbar"],
[data-testid="stSidebarCollapsedControl"], footer, #MainMenu {{ display: none !important; }}
[data-testid="stAppViewContainer"], [data-testid="stMain"] {{ background: {CANVAS_BG}; }}
[data-testid="stMainBlockContainer"], .block-container {{
  padding: 0 0 {STATUS_H}px 0 !important; max-width: 100% !important; }}
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {{ gap: 0 !important; }}
.material-symbols-rounded {{ font-family: 'Material Symbols Rounded'; font-weight: normal; font-style: normal;
  font-size: 14px; line-height: 1; letter-spacing: normal; text-transform: none; display: inline-block;
  white-space: nowrap; direction: ltr; -webkit-font-feature-settings: 'liga'; font-feature-settings: 'liga';
  -webkit-font-smoothing: antialiased; vertical-align: -2px; }}
[data-testid="stElementContainer"]:has(> .stHtml) {{ margin: 0; }}
.stHtml {{ margin: 0 !important; }}

/* ---------- menu bar (28 px) ---------- */
.st-key-menubar {{ background: {TOOLBAR_BG}; border-bottom: 1px solid {DIVIDER}; height: {MENU_H}px; min-height: {MENU_H}px;
  padding: 0 8px; align-items: center; flex-wrap: nowrap !important; }}
.pp-logo .mark {{ width: 18px; height: 18px; border-radius: 3px; background: {BLUE_700}; color: white;
  display: inline-flex; align-items: center; justify-content: center; font-size: 10px; font-weight: 700;
  font-style: italic; margin-right: 12px; letter-spacing: -1px; }}
.st-key-menubar [data-testid="stPopover"] button {{ min-height: 22px; height: 22px; padding: 0 9px; border-radius: 2px;
  font-size: 12px; color: {CHARCOAL}; border: none; background: transparent; }}
.st-key-menubar [data-testid="stPopover"] button p {{ font-size: 12px; }}
.st-key-menubar [data-testid="stPopover"] button:hover {{ background: {DIVIDER}; }}
.st-key-menubar [data-testid="stPopover"] button [data-testid="stIconMaterial"] {{ display: none; }}
.st-key-menubar [data-testid="stPopover"] button svg {{ display: none; }}
.pp-version {{ font-family: {FONT_MONO}; font-size: 11px; color: {LABEL}; text-align: right; }}
[data-testid="stPopoverBody"] {{ padding: 4px !important; min-width: 230px; border-radius: 3px;
  border: 1px solid {BORDER}; box-shadow: 0 4px 12px rgba(0,0,0,0.12); }}
[data-testid="stPopoverBody"] [data-testid="stVerticalBlock"] {{ gap: 0 !important; }}
[data-testid="stPopoverBody"] button {{ justify-content: flex-start; min-height: 26px; padding: 0 8px;
  border-radius: 2px; color: {CHARCOAL}; }}
[data-testid="stPopoverBody"] button p {{ font-size: 12px; }}
[data-testid="stPopoverBody"] button > div {{ justify-content: flex-start; width: 100%; }}
[data-testid="stPopoverBody"] button:hover:not(:disabled) {{ background: {BLUE_100}; color: {CHARCOAL}; }}
[data-testid="stPopoverBody"] button:disabled {{ color: {MUTED}; }}
[data-testid="stPopoverBody"] label p {{ font-size: 11px; color: {LABEL}; }}

/* ---------- toolbar (32 px) ---------- */
.st-key-toolbar {{ background: {TOOLBAR_BG}; border-bottom: 1px solid {BORDER}; height: {TOOLBAR_H}px; min-height: {TOOLBAR_H}px;
  padding: 0 6px; align-items: center; flex-wrap: nowrap !important; gap: 2px !important; }}
.st-key-toolbar button {{ min-height: 24px; height: 24px; width: 26px; min-width: 26px; padding: 0;
  border-radius: 3px; border: 1px solid transparent; background: transparent; color: {ICON_GREY}; }}
.st-key-toolbar button [data-testid="stIconMaterial"] {{ font-size: 16px; }}
.st-key-toolbar button:hover:not(:disabled) {{ background: #E4E5E8; border-color: {BORDER}; }}
.st-key-toolbar button:disabled {{ opacity: 0.35; background: transparent; border-color: transparent; }}
.st-key-toolbar button[data-testid="stBaseButton-primary"] {{ background: {BLUE_100}; border-color: {BLUE_700};
  color: {BLUE_700}; }}
.st-key-toolbar .st-key-tool_calibrate button[data-testid="stBaseButton-primary"] {{
  background: {CALIBRATION_BG}; border-color: {CALIBRATION}; color: {CALIBRATION_DARK}; }}
.st-key-toolbar kbd, .st-key-inspector kbd {{ display: none !important; }}
.pp-sep {{ width: 1px; height: 18px; background: {BORDER}; margin: 0 5px; }}
.pp-zoom {{ font-family: {FONT_MONO}; font-size: 10px; color: {ICON_GREY}; min-width: 38px; text-align: center; }}
.st-key-toolbar .st-key-export_btn button {{ width: auto; padding: 0 10px; margin-left: 2px; background: {BLUE_700};
  border-color: {BLUE_700}; color: white; }}
.st-key-toolbar .st-key-export_btn button p {{ font-size: 11px; font-weight: 500; }}
.st-key-toolbar .st-key-export_btn button [data-testid="stIconMaterial"] {{ font-size: 14px; }}
.st-key-toolbar .st-key-export_btn button:hover:not(:disabled) {{ background: #234A80; border-color: #234A80; }}
.st-key-toolbar .st-key-export_btn button:disabled {{ background: transparent; border-color: {BORDER};
  color: {ICON_GREY}; opacity: 0.45; }}

/* ---------- three-panel body ---------- */
[data-testid="stHorizontalBlock"]:has(> div > div > .st-key-explorer) {{ gap: 0 !important; align-items: stretch; }}
.st-key-explorer, .st-key-inspector {{ background: {PANEL_BG}; min-height: calc(100vh - {chrome + STATUS_H}px);
  padding: 8px 10px 10px 10px; height: 100%; }}
.st-key-explorer {{ border-right: 1px solid {BORDER}; }}
.st-key-inspector {{ border-left: 1px solid {BORDER}; }}
.pp-section {{ font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em;
  color: {LABEL}; margin: 2px 0 6px 0; }}
.pp-subsection {{ font-size: 11px; font-weight: 600; color: {CHARCOAL}; margin: 4px 0 4px 0; }}
.pp-divider {{ height: 1px; background: {DIVIDER}; margin: 8px -10px 8px -10px; }}
.pp-file {{ font-size: 11px; font-weight: 500; color: {CHARCOAL}; word-break: break-all; display: flex; gap: 4px; }}
.pp-fileicon {{ color: {ICON_GREY}; font-size: 13px; }}
.pp-meta, .pp-px {{ font-family: {FONT_MONO}; font-size: 10px; color: {MUTED}; padding-left: 0; margin-top: 2px; }}
.pp-meta {{ padding-left: 17px; }}
.pp-meta-sans {{ font-size: 10px; color: {MUTED}; margin-top: 2px; }}
.pp-count {{ font-family: {FONT_MONO}; font-size: 10px; color: {LABEL}; min-width: 18px; text-align: right;
  padding-right: 4px; }}
.pp-calstate {{ font-size: 11px; font-weight: 500; display: flex; align-items: center; gap: 4px; }}
.pp-calstate.ok {{ color: {SUCCESS}; }} .pp-calstate.progress {{ color: {CALIBRATION}; }}
.pp-calstate.none {{ color: {MUTED}; }} .pp-calstate.invalid {{ color: {ERROR}; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-calsummary) {{ margin-top: auto; }}
.st-key-calsummary {{ margin-top: auto; border-top: 1px solid {DIVIDER}; margin-left: -10px; margin-right: -10px;
  padding: 8px 10px 0 10px; }}

/* dataset rows */
[class*="st-key-dsrow_"] {{ border-radius: 3px; padding: 0 0 0 5px; margin-bottom: 1px; flex-wrap: nowrap !important; }}
[class*="st-key-dsrow_"]:has(button[data-testid="stBaseButton-primary"]) {{ background: {BLUE_100}; }}
[class*="st-key-dsrow_"]:hover {{ background: #E8E9EB; }}
[class*="st-key-dsrow_"]:has(button[data-testid="stBaseButton-primary"]):hover {{ background: {BLUE_100}; }}
[class*="st-key-dsrow_"] [data-testid="stCheckbox"] label {{ min-height: 24px; gap: 0; padding: 0; }}
[class*="st-key-dsrow_"] [data-testid="stCheckbox"] {{ width: 18px !important; }}
[class*="st-key-dsbtn_"] button {{ justify-content: flex-start; background: transparent !important;
  border: none !important; min-height: 24px; height: 24px; padding: 0 4px; color: {CHARCOAL} !important; }}
[class*="st-key-dsbtn_"] button p {{ display: flex; align-items: center; gap: 6px; font-size: 11px; }}
[class*="st-key-dsbtn_"] button[data-testid="stBaseButton-primary"] p {{ font-weight: 500; }}
[class*="st-key-dsbtn_"] button p::before, .st-key-table_tabs button p::before {{
  content: ""; width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; display: inline-block; }}
.st-key-add_dataset button {{ color: {BLUE_700}; min-height: 24px; height: 24px; padding: 0 4px; margin-top: 4px; }}
.st-key-add_dataset button p {{ font-size: 11px; font-weight: 500; }}
{dots}

/* compact form controls (24 px) */
.st-key-explorer label p, .st-key-inspector label p {{ font-size: 10px !important; color: {LABEL}; }}
.st-key-explorer [data-testid="stWidgetLabel"], .st-key-inspector [data-testid="stWidgetLabel"] {{
  min-height: 14px; margin-bottom: 1px; }}
.st-key-explorer [data-testid="stVerticalBlock"], .st-key-inspector [data-testid="stVerticalBlock"] {{ gap: 4px; }}
.st-key-inspector [data-testid="stHorizontalBlock"] {{ gap: 6px !important; }}
.st-key-explorer input, .st-key-inspector input {{ font-size: 11px; height: 24px; padding: 0 6px; }}
.st-key-explorer [data-testid="stTextInputRootElement"], .st-key-inspector [data-testid="stTextInputRootElement"] {{
  height: 24px; min-height: 24px; border-radius: 2px; }}
.st-key-explorer [data-baseweb="input"], .st-key-inspector [data-baseweb="input"],
.st-key-explorer [data-baseweb="select"] > div, .st-key-inspector [data-baseweb="select"] > div {{
  min-height: 24px; height: 24px; border-radius: 2px; }}
.st-key-inspector [data-testid="stSelectbox"] [role="group"], .st-key-explorer [data-testid="stSelectbox"] [role="group"] {{
  min-height: 24px; height: 24px; border-radius: 2px; }}
.st-key-inspector [data-testid="stSelectbox"] input, .st-key-explorer [data-testid="stSelectbox"] input {{ height: 22px; }}
.st-key-inspector [data-testid="stSelectbox"] svg, .st-key-explorer [data-testid="stSelectbox"] svg {{ width: 16px; height: 16px; }}
.st-key-inspector [class*="st-key-ref_"] input, .st-key-inspector .st-key-ds_color + div {{ font-family: {FONT_MONO}; }}
.st-key-inspector input:disabled {{ background: #ECEDEF; }}
.st-key-explorer button, .st-key-inspector button {{ min-height: 24px; height: 26px; border-radius: 2px; }}
.st-key-explorer button p, .st-key-inspector button p {{ font-size: 11px; }}
.st-key-inspector .st-key-ds_delete button {{ color: {ERROR}; }}
.st-key-inspector .st-key-ds_delete button:hover {{ border-color: {ERROR}; }}
.st-key-inspector [data-testid="stColorPicker"] > div > div {{ width: 100%; }}
.st-key-inspector [data-testid="stColorPickerBlock"] {{ width: 22px; height: 22px; }}
[class*="st-key-refpx_"] {{ flex-wrap: nowrap !important; margin-top: -2px; }}
[class*="st-key-ref_replace_"] button {{ min-height: 18px !important; height: 18px !important; padding: 0 2px; }}
[class*="st-key-ref_replace_"] button p {{ font-size: 10px !important; color: {BLUE_700}; }}
.pp-field-label {{ font-size: 10px; color: {LABEL}; min-height: 14px; margin-bottom: 1px; line-height: 1.6; }}
.pp-readonly {{ font-family: {FONT_MONO}; font-size: 11px; height: 24px; line-height: 22px; padding: 0 6px;
  border: 1px solid {BORDER}; border-radius: 2px; background: #ECEDEF; color: {CHARCOAL}; }}
.pp-banner {{ background: {CALIBRATION_BG}; border: 1px solid {CALIBRATION_BORDER}; border-radius: 3px;
  padding: 7px 10px; margin-bottom: 6px; }}
.pp-banner b {{ display: block; font-size: 11px; font-weight: 600; color: #92400E; }}
.pp-banner span {{ display: block; font-size: 10px; color: #A16207; line-height: 1.45; margin-top: 2px; }}
.pp-msg-error {{ font-size: 10px; color: {ERROR}; line-height: 1.4; }}
.pp-msg-warn {{ font-size: 10px; color: {CALIBRATION_DARK}; line-height: 1.4; }}
.pp-msg-ok {{ font-size: 10px; color: {SUCCESS}; line-height: 1.4; }}
.pp-ref {{ display: flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 500; color: {CHARCOAL};
  margin-top: 4px; }}
.pp-ref .tri {{ width: 0; height: 0; border-left: 4px solid transparent; border-right: 4px solid transparent;
  border-bottom: 7px solid {CALIBRATION}; }}
.pp-ref.pending {{ color: {MUTED}; }}
.pp-ref.pending .tri {{ border-bottom-color: {BORDER}; }}
.pp-ref .ok, .pp-ref .wait {{ margin-left: auto; font-size: 12px; }}
.pp-ref .ok {{ color: {SUCCESS}; }} .pp-ref .wait {{ color: {BORDER}; }}
.pp-progress {{ height: 3px; background: {DIVIDER}; border-radius: 2px; margin-top: 8px; overflow: hidden; }}
.pp-progress div {{ height: 100%; background: {CALIBRATION}; }}
.pp-progress-label {{ font-size: 10px; color: {LABEL}; text-align: center; margin-top: 3px; }}
.pp-selected {{ font-size: 11px; font-weight: 500; display: flex; align-items: center; gap: 6px; }}
.pp-selected .dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}

/* ---------- canvas & data workspace ---------- */
.st-key-workspace {{ background: {CANVAS_BG}; padding: 0; }}
.st-key-workspace iframe {{ display: block; }}
.st-key-datapanel {{ background: white; border-top: 1px solid {BORDER}; }}
.st-key-datahead {{ background: {PANEL_BG}; border-bottom: 1px solid {BORDER}; min-height: 27px;
  flex-wrap: nowrap !important; align-items: stretch !important; }}
.pp-datalabel {{ padding: 7px 10px 0 10px; margin: 0; border-right: 1px solid {BORDER}; height: 100%; }}
.st-key-table_tabs [data-testid="stButtonGroup"] > div {{ gap: 0 !important; }}
.st-key-table_tabs button {{ min-height: 26px; height: 26px; border-radius: 0 !important; border: none !important;
  border-right: 1px solid {BORDER} !important; background: transparent; padding: 0 12px; }}
.st-key-table_tabs button p {{ display: flex; align-items: center; gap: 5px; font-size: 11px; color: {LABEL}; }}
.st-key-table_tabs button[aria-checked="true"], .st-key-table_tabs button[kind="segmented_controlActive"],
.st-key-table_tabs button[data-testid="stBaseButton-segmented_controlActive"] {{
  background: white !important; box-shadow: inset 0 -2px 0 {BLUE_700}; }}
.st-key-table_tabs button[data-testid="stBaseButton-segmented_controlActive"] p {{ color: {CHARCOAL}; font-weight: 500; }}
{tabs}
.pp-empty-table {{ font-size: 11px; color: {LABEL}; padding: 14px 12px; min-height: 190px; background: white; }}
.st-key-datapanel [data-testid="stDataFrame"] {{ border-radius: 0; }}

/* ---------- empty (upload) state ---------- */
.st-key-emptystate [data-testid="stVerticalBlock"] {{ gap: 0 !important; }}
.st-key-emptystate {{ background: {CANVAS_BG}; min-height: calc(100vh - {chrome + STATUS_H}px); padding-top: 22vh; }}
.pp-drop-title {{ display: flex; flex-direction: column; align-items: center; gap: 4px; padding: 26px 0 4px 0;
  border: 2px dashed {MUTED}; border-bottom: none; background: #E4E5E8; border-radius: 4px 4px 0 0; }}
.pp-drop-title .material-symbols-rounded {{ font-size: 44px; color: {MUTED}; font-weight: 200; }}
.pp-drop-title b {{ font-size: 14px; font-weight: 600; color: {CHARCOAL}; margin-top: 6px; }}
.pp-drop-title span {{ font-size: 12px; color: {ICON_GREY}; }}
.pp-drop-title u {{ color: {BLUE_700}; font-weight: 500; }}
.pp-drop-title small {{ font-size: 11px; color: {MUTED}; margin-top: 8px; }}
.st-key-emptystate [data-testid="stFileUploader"] {{ border: 2px dashed {MUTED}; border-top: none;
  background: #E4E5E8; border-radius: 0 0 4px 4px; padding: 6px 18px 22px 18px; margin-bottom: 18px; }}
.st-key-emptystate [data-testid="stFileUploaderDropzone"] {{ background: rgba(255,255,255,0.55); border-radius: 3px; }}
.pp-getting-started {{ background: {TABLE_HEADER}; border: 1px solid {BORDER}; border-radius: 3px;
  padding: 12px 16px; font-size: 11px; color: {ICON_GREY}; line-height: 1.7; display: flex; gap: 10px;
  margin: 0 22px; }}
.pp-getting-started .material-symbols-rounded {{ font-size: 15px; color: {LABEL}; margin-top: 2px; }}
.pp-getting-started b {{ color: {CHARCOAL}; font-weight: 600; }}

/* ---------- status bar (22 px, fixed) ---------- */
.pp-statusbar {{ position: fixed; left: 0; right: 0; bottom: 0; height: {STATUS_H}px; z-index: 1000;
  background: {STATUS_BG}; border-top: 1px solid {BORDER}; display: flex; align-items: center;
  padding: 0 8px; font-family: {FONT_MONO}; font-size: 10px; color: {ICON_GREY}; }}
.pp-statusbar .seg {{ padding: 0 10px; border-right: 1px solid {BORDER}; white-space: nowrap;
  display: flex; align-items: center; gap: 5px; line-height: 12px; }}
.pp-statusbar .seg:first-child {{ padding-left: 0; }}
.pp-statusbar .mode {{ font-weight: 500; color: {CHARCOAL}; }}
.pp-statusbar .k {{ color: {MUTED}; }}
.pp-statusbar .hint {{ color: {LABEL}; }}
.pp-statusbar .dot {{ width: 6px; height: 6px; border-radius: 50%; display: inline-block; }}
.pp-statusbar .right {{ margin-left: auto; color: {MUTED}; border: none; padding-right: 0; }}
[data-testid="stToastContainer"] {{ top: auto !important; bottom: 30px !important; }}
</style>
"""
