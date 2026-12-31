# Antigravity prompt for VidyaVerse Maths Chapter 1

Implement and test the complete **Playing with Numbers** quiz in my existing VidyaVerse application for Maharashtra State Board, Standard IV, Mathematics, Chapter 1, English medium. Make the changes directly in the project. Use the attached playable HTML as the visual and interaction reference for the six maths games. Deliver exactly 10 scored questions in one round.

## Protect the existing player

1. Locate the actual Maths Chapter 1 route, lesson data, slide completion event, quiz components, theme, assets, audio controls and score storage. Follow the existing framework and project conventions. Do not guess a route or create a separate quiz page.
2. **Keep the existing quiz backgrounds exactly as they are.** Reuse the current start, question and result backgrounds, crop, lighting, overlays, positions and border radius. Keep the question background mounted throughout questions 1–10 and during feedback. Animate only the foreground. Never import the demo’s scenery, apply global styles, embed its HTML in an iframe or use screenshots as the interface.
3. After slide 6, stop lesson autoplay and narration. Offer the existing Start Quiz button in the same player. Retain the option to return to the chapter. Keep the app header, sidebar, chapter title, page layout, player position and other subjects unchanged. Preserve Listen, sound, fullscreen, existing accessibility controls and normal lesson navigation.
4. Reuse the current quiz engine and existing fill-in-the-blank and MCQ components. Add six reusable interactive renderers. Register the new data only for Maths Chapter 1. Store questions in data and select the renderer by type, never by question number.

## Reference files

Open `reference/Playing-with-Numbers(1).html` locally to compare the six activities. The original upload has the same filename. The kit includes smaller `reference/interaction-reference.js` and `reference/layout-reference.css` files for reading. Use these as references only. Adapt the logic to the app component lifecycle. Ignore the demo’s six-question limit, sample round switching, standalone page scaling, global listeners and background definitions.

Use `questions.json` as the fixed question bank. Adapt its keys to the existing schema as necessary. The exact content is also below. Use only the two foreground sprite sheets from `assets/`. If working from the HTML alone, extract the embedded PNGs from the bicycle and hill/chest background-image declarations. Do not send the reference files or their base64 data to the production bundle.

## Fixed order and answer key

Keep this order on first play. The invitation, feedback, review and result screens never count as questions. Do not show the answer key, correct order or solved state before a child responds.

### 1. Number Hunt — number_hunt

**Circle all the even numbers.** Show two rows of four large dark-blue tiles.

- Row 1 — 1,248 · 735 · 3,906 · 4,821
- Row 2 — 563 · 2,470 · 917 · 6,512

Tap a tile to draw a glowing gold oval and change it to teal. Tap again to erase. Accept exactly the set **1,248, 3,906, 2,470, 6,512** in any order. A missing or extra tile earns no star. Hint the child to look at the last digit.

### 2. Fill in the blank — fill_blank

**999 + 1 = ____**

A) 990 · B) 1,000 · C) 1,001 · D) 1,100

Correct **B**. One thousand is the smallest four-digit number.

### 3. Digit Builder — digit_builder

**Make the smallest four-digit number.** Start with the four draggable cards **6, 4, 0, 5** in the rack. Provide four empty gold-dashed slots labelled Thousands, Hundreds, Tens and Ones. Drag a card into a slot or tap a card to fill the next empty slot. Support returning cards and swapping occupied slots. Use each card once. Accept **4,056**. Explain why zero cannot go first.

### 4. Multiple choice — mcq

**What is the face value of 5 in 3,582?**

A) 500 · B) 50 · C) 5,000 · D) 5

Correct **D**. The face value is 5. Its place value is 500.

### 5. Place Value Pairs — place_value_pairs

**Match each digit in 3,726 to its value.** Show 3, 7, 2, 6 down the left and 20, 3,000, 6, 700 down the right. Connect sockets with coloured curved lines by dragging or tapping two endpoints. Replace an old connection when either endpoint is reused. Allow undo. Keep lines attached on resize.

Accept all four pairs together — **3 → 3,000, 7 → 700, 2 → 20, 6 → 6**. Show the expanded form after success.

### 6. Bicycle Shop — bicycle_shop

**Sort the bikes from lowest to highest price.** Start in this order — red ₹5,225, blue ₹3,599, green ₹6,750, yellow ₹4,399. Keep each picture and price linked as one movable object. Lift the active card slightly, preview its landing position and animate neighbours into place. Support dragging or tapping two bikes to swap. Include a direction arrow from Lowest price to Highest price.

Accept **blue → yellow → red → green**. The ordered prices are ₹3,599 < ₹4,399 < ₹5,225 < ₹6,750.

### 7. Fill in the blank — fill_blank

**One thousand is equal to ____ hundreds.**

A) 10 · B) 100 · C) 1 · D) 1,000

Correct **A**. Show 10 × 100 = 1,000.

### 8. Peak Challenge — peak_challenge

**Draw <, > or = between the heights.** Show Saptshrungi at 1,416 m on the left and Harishchandragad at 1,424 m on the right, with their respective illustrations. Place a gold-dashed writing area between them. Draw smooth golden strokes using a finger, stylus or mouse. Recognise a left or right wedge and two horizontal strokes locally. Provide Clear and keyboard input for the three signs. If a stroke is unclear, invite a redraw without counting an attempt. Clear stale recognition when the drawing changes.

Accept **<**. The thousands and hundreds match. Compare the tens digits to see why 1,416 m < 1,424 m.

### 9. Multiple choice — mcq

**Which number means seven thousand and twenty-seven?**

A) 7,207 · B) 7,270 · C) 7,027 · D) 7,702

Correct **C**. There are 7 thousands, 0 hundreds, 2 tens and 7 ones.

### 10. Treasure Lock — treasure_lock

**Unlock the chest with 8,000 + 600 + 2.** Show four colourful digit wheels starting at **7, 5, 1, 3** beside a locked chest. Each wheel rolls from 0 to 9 using arrows, swipe or keyboard. Use an **Unlock** button. Accept **8,602**. Zero holds the tens place. Open the chest, release a few golden stars and show See Results after the final answer.

## Interaction and visual details

- Match the reference’s rounded controls, warm white question text, gold headings, bright blue, teal, purple and coral accents, subtle depth and large gold primary button. Reuse project typography and icons. Keep the children visible at the edges and the play area clear. Keep all question text, labels, amounts and controls live.
- For the two blanks, show one inline dashed box and the four answer buttons in the app’s familiar A–D grid. Insert the tapped choice into the blank. For the two MCQs, display the same four-button grid without the blank. Use immediate feedback on selection for both types. Allow another choice after a miss.
- For the six games use Reset and Check answer, except for Unlock on question 10. Reset only the current unsolved activity. Display a short action hint in the existing footer. Keep screen transitions around 200–300 ms. Use a gentle lift, snap or ring animation where appropriate.
- Use the exact transparent art. In `assets/bicycles.png`, the top row is blue and yellow, the bottom row red and green. In `assets/hills-and-chests.png`, the top row is Saptshrungi and Harishchandragad, the bottom row closed and open chest. Use a separate sprite viewport for each quadrant. Preserve aspect ratios. No visible adjoining tiles or opaque image backgrounds.
- Top left shows Q 1 / 10, centre shows ten progress stars, top right shows earned stars. Derive these from the question array and unique solved IDs. Remove all assumptions that the quiz ends at six. On narrow screens condense the progress trail without hiding the current question or count.
- Follow the demo’s practice scoring. A correct solution earns one star, including after a retry. Preserve first-attempt accuracy separately if the app tracks it. Never award twice on a double tap, refresh, review or repeated submission. On a miss, keep the work editable and give a targeted hint. No harsh buzzer, deduction or forced advance.
- On success, lock the answer, animate one star into the progress row, show light confetti near the sides for under a second and display the explanation. Wait for Next question. Respect reduced motion and mute preferences. Stop speech and clear pending effects when navigating.
- Reuse the existing results screen after all 10 are solved. Show the earned total out of 10 once, one short congratulatory message, Review answers and Play again. Keep Back to chapter available. No fireworks or new background. Replay resets the attempt and retains the same ten questions.
- Use responsive layouts relative to the player. Keep text, actions and artwork readable at 1366 × 768 and 1920 × 1080. Provide a usable portrait layout, at least 44 px touch targets, visible focus, keyboard equivalents and non-colour feedback. Confine drawing and drag gesture handling to the play controls.

## Verify before finishing

Run the project’s build, type checks and tests. Complete the actual quiz on desktop and a touch viewport. Test an extra circled odd number, a leading zero, duplicate matches, a wrong bike order, an unreadable sign, an incorrect lock code, a retry, double submission, review and replay. Verify 6 interactive questions + 2 blanks + 2 MCQs, four choices on each standard question, correct scoring and an unchanged background throughout. Check that other subjects and the original lesson still work.

Return the changed files, test outcomes, any limitations and screenshots of all eight question types plus the results page. Implement the feature in the app and verify it before reporting completion.
