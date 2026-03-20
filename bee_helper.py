"""
=============================================================================
Spelling Bee Helper App
=============================================================================
Initialization (Parameters/Dependencies):
- Requires libraries: streamlit, pandas, re, datetime, zoneinfo
- Inputs: Raw text pasted from the NYT Spelling Bee hints page (Grid & Two-Letter list),
  and a string of user-found words.

Intended Call:
- Run via terminal: `python -m streamlit run bee_helper.py`
- Or deploy via Streamlit Community Cloud for browser-based access.

Algorithmic Logic (Step-by-Step):
1. UI Configuration: Injects CSS to hide default elements. Sets column gaps.
2. State Management: Initializes `st.session_state` to persist the raw input strings.
3. Instructions UI: Renders an interactive `st.expander` containing a step-by-step
   usage guide. Dynamically generates today's NYT hints URL using `datetime` and 
   `zoneinfo` to ensure Eastern Time alignment regardless of server location.
4. Parse Metadata: Extracts 'PANGRAMS: X', 'WORDS: X', and 'POINTS: X'.
5. Parse Grid Headers/Rows: 
   - Uses strict regex `(?<![a-zA-Z])([a-zA-Z]|Total|Σ)\s*:\s*([-\d\s]+)` to 
     capture letter rows and the summary row.
   - Slices characters into length matrices and a total column.
6. Parse Two-Letter List: Uses regex to find hint pairs.
7. Deduplicate Inputs: Parses user's words, strips whitespace/symbols, casts to `set`.
8. Scoring & Calculation: 
   - Calculates score: 4-letters = 1pt, >4 letters = length, Pangram = +7pts.
   - Calculates rank thresholds based on NYT fixed percentages.
   - Decrements the specific [first_letter][length] cell.
   - Decrements the specific letter's 'Total' cell.
   - Decrements the summary row [Σ][length] cell (Column Total).
   - Decrements the summary row [Σ]['Total'] cell (Grand Total).
   - Decrements the corresponding [first_two_letters] count.
9. Matrix Styling: Resets the index to convert 'Letter' to a standard column, 
   applies a CSS background/weight via Pandas Styler to that subset, and hides 
   the true integer index during render.
   
Expected Outputs/Side Effects:
- Renders a reactive Streamlit UI with exactly 8 matrix rows. The first column 
  is shaded using a subset-mapped Pandas Styler. Instruction text is optimized 
  for non-technical users with a dynamically updating date link based on NYT time.
  Step 1 is wrapped in an auto-collapsing expander.
=============================================================================
"""

import streamlit as st
import pandas as pd
import re
from datetime import datetime
from zoneinfo import ZoneInfo

class BeeConstants:
    DEFAULT_MIN_LENGTH = 4
    FALLBACK_MAX_LENGTH = 9
    EXPECTED_LETTERS = 7
    ZERO_DISPLAY_CHAR = "-"
    TOTAL_COLUMN_NAME = "Total"
    SIGMA_CHAR = "Σ"
    
    RANK_PCTS = [
        ("Beginner", 0.00), ("Good Start", 0.02), ("Moving Up", 0.05),
        ("Good", 0.08), ("Solid", 0.15), ("Nice", 0.25),
        ("Great", 0.40), ("Amazing", 0.50), ("Genius", 0.70), ("Queen Bee", 1.00)
    ]

class BeeParser:
    @staticmethod
    def parse_metadata(text):
        words_match = re.search(r'WORDS:\s*(\d+)', text, re.IGNORECASE)
        pangrams_match = re.search(r'PANGRAMS?:\s*(\d+)', text, re.IGNORECASE)
        points_match = re.search(r'POINTS:\s*(\d+)', text, re.IGNORECASE)
        
        total_words = int(words_match.group(1)) if words_match else 0
        total_pangrams = int(pangrams_match.group(1)) if pangrams_match else 0
        total_points = int(points_match.group(1)) if points_match else 0
        return total_words, total_pangrams, total_points

    @staticmethod
    def parse_grid(text):
        header_match = re.search(r'(4[\s\d]+)(?:Σ|Total|Two|$)', text, re.IGNORECASE)
        
        if header_match:
            lengths = [int(x) for x in re.findall(r'\d+', header_match.group(1))]
        else:
            lengths = list(range(BeeConstants.DEFAULT_MIN_LENGTH, BeeConstants.FALLBACK_MAX_LENGTH + 1))

        num_length_cols = len(lengths)
        
        # Negative lookbehind prevents matching 'S:' from 'WORDS:' or 't:' from 'list:'
        rows_raw = re.findall(r'(?<![a-zA-Z])([a-zA-Z]|Total|Σ)\s*:\s*([-\d\s]+)', text, re.IGNORECASE)
        
        if not rows_raw:
            return None

        data = []
        for char, val_str in rows_raw:
            char = char.upper()
            
            if char == 'TOTAL' or char == 'Σ': 
                char = BeeConstants.SIGMA_CHAR
                
            if len(char) != 1:
                continue
                
            val_str = val_str.strip()
            
            if re.search(r'\s', val_str):
                vals = val_str.split()
                row_lengths = vals[:num_length_cols]
                row_total = vals[-1] if len(vals) > num_length_cols else "0"
            else:
                row_lengths = list(val_str[:num_length_cols])
                row_total = val_str[num_length_cols:] if len(val_str) > num_length_cols else "0"
                
            while len(row_lengths) < num_length_cols:
                row_lengths.append(BeeConstants.ZERO_DISPLAY_CHAR)
                
            row_dict = {'Letter': char}
            for i, length in enumerate(lengths):
                row_dict[str(length)] = row_lengths[i]
            
            row_dict[BeeConstants.TOTAL_COLUMN_NAME] = row_total
            data.append(row_dict)

        df = pd.DataFrame(data).set_index('Letter')
        df = df[~df.index.duplicated(keep='last')]
        return df

    @staticmethod
    def parse_two_letters(text):
        matches = re.findall(r'\b([a-z]{2})[-:\s]+(\d+)\b', text.lower())
        return {k.upper(): int(v) for k, v in matches}

def safe_rerun():
    try:
        st.rerun()
    except AttributeError:
        st.experimental_rerun()

def main():
    st.set_page_config(page_title="Bee Text Helper", layout="wide")
    
    hide_ui_style = """
        <style>
        #MainMenu {visibility: hidden;}
        header {visibility: hidden;}
        footer {visibility: hidden;}
        .stDeployButton {display: none;}
        </style>
    """
    st.markdown(hide_ui_style, unsafe_allow_html=True)
    
    st.title("🐝 Spelling Bee Live Helper")

    # Generate today's URL dynamically using the NYT timezone (Eastern Time)
    nyt_timezone = ZoneInfo("America/New_York")
    today_str = datetime.now(nyt_timezone).strftime("%Y/%m/%d")
    dynamic_hints_url = f"https://www.nytimes.com/{today_str}/crosswords/spelling-bee-forum.html"

    with st.expander("📖 How to use this app"):
        st.markdown(f"""
        **Step 1: Load Today's Hints**
        1. Open the [NYT Spelling Bee Hints page]({dynamic_hints_url}).
        2. Highlight the text starting from **"Center letter is in bold"** all the way down through the end of the **"Two letter list"**.
        3. Copy it, paste it into the first box below, and click **Load Hints**.

        **Step 2: Enter Your Found Words**
        1. Open your active Spelling Bee game.
        2. Copy your list of solved words (you can just highlight and copy the whole list).
        3. Paste them into the second box and click **Update Grid**.

        **Step 3: Play!**
        * The **Remaining Grid** tells you exactly how many words of each length and starting letter you are missing.
        * The **Remaining 2-Letter Hints** tells you exactly which starting pairs are left.
        * As you find new words, simply paste them into the box and click **Update Grid** again to keep your dashboard accurate.
        * You can also click the clear button, paste in all your found words, and then click Update Grid.
        """)

    if 'hints_text' not in st.session_state:
        st.session_state.hints_text = ""
    if 'words_text' not in st.session_state:
        st.session_state.words_text = ""

    # --- Step 1: Hints Input ---
    # The expander starts open if hints_text is empty, and collapses automatically once loaded.
    with st.expander("1. Paste Hints Text", expanded=(not bool(st.session_state.hints_text))):
        with st.form("hints_form"):
            hints_val = st.text_area("Paste the grid and 2-letter hints from the NYT Spelling Bee hints page here, starting from Center Letter is in Bold, through the end of the 2-letter list:", value=st.session_state.hints_text, height=150)
            if st.form_submit_button("Load Hints"):
                st.session_state.hints_text = hints_val
                safe_rerun()

    if st.session_state.hints_text:
        total_words, total_pangrams, total_points = BeeParser.parse_metadata(st.session_state.hints_text)
        grid_source = BeeParser.parse_grid(st.session_state.hints_text)
        tl_source = BeeParser.parse_two_letters(st.session_state.hints_text)

        if grid_source is not None:
            # --- Step 2: Words Input ---
            st.subheader("2. Enter Found Words")
            with st.form("words_form"):
                words_val = st.text_area("Cut and Paste all your solved words here and click Update Grid:", value=st.session_state.words_text, height=100)
                c1, c2 = st.columns([1.5, 8.5])
                if c1.form_submit_button("Update Grid", use_container_width=True):
                    st.session_state.words_text = words_val
                    safe_rerun()
                if c2.form_submit_button("Clear Words"):
                    st.session_state.words_text = ""
                    safe_rerun()

            # --- Score and Calculation Logic ---
            raw_words = list(set([w.upper().strip() for w in re.split(r'[\s,]+', st.session_state.words_text) if w]))

            live_grid = grid_source.copy()
            live_tl = tl_source.copy()
            
            found_pangrams = 0
            current_score = 0

            for word_raw in raw_words:
                word = re.sub(r'[^A-Z]', '', word_raw)
                if not word: 
                    continue
                
                word_length = len(word)
                is_pangram = len(set(word)) >= BeeConstants.EXPECTED_LETTERS
                
                score = 1 if word_length == 4 else word_length
                if is_pangram:
                    score += 7
                    found_pangrams += 1
                    
                current_score += score

                f_letter, w_length_str = word[0], str(word_length)
                
                if f_letter in live_grid.index and w_length_str in live_grid.columns:
                    try:
                        curr = live_grid.at[f_letter, w_length_str]
                        if curr != BeeConstants.ZERO_DISPLAY_CHAR:
                            live_grid.at[f_letter, w_length_str] = str(max(0, int(curr) - 1))
                    except ValueError: pass
                
                if f_letter in live_grid.index:
                    try:
                        curr_tot = live_grid.at[f_letter, BeeConstants.TOTAL_COLUMN_NAME]
                        if curr_tot != BeeConstants.ZERO_DISPLAY_CHAR:
                            live_grid.at[f_letter, BeeConstants.TOTAL_COLUMN_NAME] = str(max(0, int(curr_tot) - 1))
                    except ValueError: pass

                if BeeConstants.SIGMA_CHAR in live_grid.index and w_length_str in live_grid.columns:
                    try:
                        curr_col_tot = live_grid.at[BeeConstants.SIGMA_CHAR, w_length_str]
                        if curr_col_tot != BeeConstants.ZERO_DISPLAY_CHAR:
                            live_grid.at[BeeConstants.SIGMA_CHAR, w_length_str] = str(max(0, int(curr_col_tot) - 1))
                    except ValueError: pass
                    
                if BeeConstants.SIGMA_CHAR in live_grid.index:
                    try:
                        curr_grand_tot = live_grid.at[BeeConstants.SIGMA_CHAR, BeeConstants.TOTAL_COLUMN_NAME]
                        if curr_grand_tot != BeeConstants.ZERO_DISPLAY_CHAR:
                            live_grid.at[BeeConstants.SIGMA_CHAR, BeeConstants.TOTAL_COLUMN_NAME] = str(max(0, int(curr_grand_tot) - 1))
                    except ValueError: pass
                
                pref = word[:2]
                if pref in live_tl:
                    live_tl[pref] = max(0, live_tl[pref] - 1)

            # --- Rank Calculation ---
            thresholds = [(name, int(total_points * pct + 0.5)) for name, pct in BeeConstants.RANK_PCTS]
            
            curr_rank = "Beginner"
            next_rank = "Queen Bee"
            points_to_next = 0
            
            for i in range(len(thresholds)):
                if current_score >= thresholds[i][1]:
                    curr_rank = thresholds[i][0]
                    if i + 1 < len(thresholds):
                        next_rank = thresholds[i+1][0]
                        points_to_next = thresholds[i+1][1] - current_score
                    else:
                        next_rank = "Max Level"
                        points_to_next = 0

            # --- Dashboard UI ---
            st.divider()
            
            st.markdown(f"### Current Rank: **{curr_rank}** ({current_score} pts)")
            if points_to_next > 0:
                st.markdown(f"<div style='font-size: 1.1rem; color: var(--primary-color); font-weight: 600; margin-bottom: 15px;'>{points_to_next} points to next rank ({next_rank} at {current_score + points_to_next} pts)</div>", unsafe_allow_html=True)
            else:
                st.caption("You have reached Queen Bee!")
                
            st.progress(min(current_score / max(1, total_points), 1.0))
            st.write("") 

            m1, m2 = st.columns(2)
            with m1:
                st.metric("Words", f"{len(raw_words)} / {total_words}")
            with m2:
                st.metric("Pangrams", f"{found_pangrams} / {total_pangrams}")

            # --- Presentation Layer ---
            display_grid = live_grid.reset_index().replace('0', BeeConstants.ZERO_DISPLAY_CHAR)
            
            style_rule = lambda _: 'background-color: rgba(128, 128, 128, 0.15); font-weight: 600;'
            
            if hasattr(display_grid.style, 'map'):
                styled_grid = display_grid.style.map(style_rule, subset=['Letter'])
            else:
                styled_grid = display_grid.style.applymap(style_rule, subset=['Letter'])

            c1, c2 = st.columns([3, 2], gap="large")
            with c1:
                st.dataframe(styled_grid, hide_index=True, use_container_width=True)
                
            with c2:
                st.markdown("<br>", unsafe_allow_html=True)
                rem = sorted([f"**{k}**: {v} <span style='font-weight: 700; color: #111;'>({tl_source[k]})</span>" for k, v in live_tl.items() if v > 0])
                if rem:
                    st.markdown("<br>".join(rem), unsafe_allow_html=True)
                else:
                    st.success("All patterns found!")
        else:
            st.warning("Could not detect the Grid structure. Ensure the paste includes rows like 'g: 4 2 2 - - - 8'")

if __name__ == "__main__":
    main()
