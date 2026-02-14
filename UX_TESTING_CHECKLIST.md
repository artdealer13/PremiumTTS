# UX Testing Checklist ✅

**Quick manual test guide for all UX improvements**

---

## 🧪 Testing Steps

### 1. Advanced Settings Accordion

**URL:** http://127.0.0.1:8000

**Steps:**
1. [ ] Open app in browser
2. [ ] Scroll to "Audio Settings" section
3. [ ] Should see "Advanced Settings" button with ⚙️ icon
4. [ ] Advanced settings should be **HIDDEN by default**
5. [ ] Click "Advanced Settings"
6. [ ] Should expand and show: Format, Sample Rate, Speed, Emotion
7. [ ] Arrow icon should rotate 180°
8. [ ] Click again - should collapse with smooth animation

**Expected Result:**
- ✅ By default: Only essential controls visible (Text, Voice, Language)
- ✅ Click expands accordion smoothly (max-height transition)
- ✅ Click again collapses accordion

---

### 2. Tooltips

**Steps:**
1. [ ] Click "Advanced Settings" to expand
2. [ ] Hover over ℹ️ icon next to "Format"
3. [ ] Should see tooltip: "MP3 = best compatibility, OGG = smallest size, LPCM = best quality"
4. [ ] Hover over ℹ️ next to "Sample Rate"
5. [ ] Should see tooltip: "Higher = better quality, larger file"
6. [ ] Hover over ℹ️ next to "Speech Speed"
7. [ ] Should see tooltip: "0.7x = learning, 1.0x = normal, 1.5x = audiobooks"
8. [ ] Hover over ℹ️ next to "Emotion"
9. [ ] Should see tooltip: "Neutral = news, Good = stories, Evil = warnings"

**Expected Result:**
- ✅ Tooltips appear on hover
- ✅ Tooltips are readable (dark background, white text)
- ✅ Tooltips positioned above icon (bottom: 125%)
- ✅ Arrow pointer visible

---

### 3. Mobile Optimization

**Steps:**
1. [ ] Open DevTools (F12)
2. [ ] Click "Toggle device toolbar" (Cmd+Shift+M)
3. [ ] Select "iPhone 14 Pro" or "iPad Mini"
4. [ ] Check all buttons are **minimum 44px height**
5. [ ] Check font-size is **16px** (prevents iOS zoom)
6. [ ] Synthesize button should be **full width**
7. [ ] Accordion header should have larger padding (1rem)
8. [ ] Voice grid should be **2 columns** (not 4)

**Expected Result:**
- ✅ All touch targets ≥44x44px (Apple HIG)
- ✅ Font-size 16px (no zoom on input focus)
- ✅ Responsive layout on mobile
- ✅ Easy to tap with thumb

**Test on Real Device (Optional):**
- [ ] Open on iPhone/iPad
- [ ] Tap all buttons - should feel responsive
- [ ] Type in textarea - should NOT zoom

---

### 4. Auto-Detect Language

**Steps:**
1. [ ] Clear text area
2. [ ] Paste Russian text: "Привет мир! Как дела?"
3. [ ] Click "Auto-Detect" button next to language selector
4. [ ] Language should switch to **🇷🇺 Русский**
5. [ ] Clear text area
6. [ ] Paste English text: "Hello world! How are you?"
7. [ ] Click "Auto-Detect"
8. [ ] Language should switch to **🇺🇸 English**
9. [ ] Clear text area
10. [ ] Paste mixed text: "Hello мир! How дела?"
11. [ ] Click "Auto-Detect"
12. [ ] Open Console (F12) - should see "Auto-detected: Mixed language"

**Expected Result:**
- ✅ Russian text → switches to Russian
- ✅ English text → switches to English
- ✅ Mixed text → suggests Mixed Mode in console
- ✅ Button has magic wand icon 🪄

---

### 5. Enhanced Error Messages

**Steps to simulate errors:**

#### Test 1: Empty Text Error
1. [ ] Clear text area
2. [ ] Click "Synthesize Speech"
3. [ ] Should see: "Please enter text to synthesize"

#### Test 2: No Voice Selected Error
1. [ ] Enter text: "Test"
2. [ ] Deselect all voices (refresh page)
3. [ ] Click "Synthesize Speech"
4. [ ] Should see: "Please select a voice"

#### Test 3: Network Error (fake)
1. [ ] Open DevTools → Network tab
2. [ ] Enable "Offline" mode
3. [ ] Enter text: "Test"
4. [ ] Select voice
5. [ ] Click "Synthesize Speech"
6. [ ] Should see: "❌ 🌐 Cannot connect to server" (with emoji)

#### Test 4: API Key Error (if misconfigured)
1. [ ] Temporarily break API key in `yandex_api_env.sh`
2. [ ] Restart server
3. [ ] Try to synthesize
4. [ ] Should see: "❌ 🔑 Authorization error: Check your Yandex API key"

**Expected Result:**
- ✅ Error messages have emojis (🌐, 🔑, ⏱️, ⚠️)
- ✅ Messages are actionable ("Check your API key" not just "401")
- ✅ Red background for errors
- ✅ Auto-hide after 5 seconds for info/success

---

### 6. Progress Bar (for Large Texts)

**Steps:**
1. [ ] Create large text file (>10,000 characters)
2. [ ] Paste into text area
3. [ ] Select voice
4. [ ] Click "Synthesize Speech"
5. [ ] Should see progress section appear automatically
6. [ ] Progress bar should fill from 0% to 100%
7. [ ] Should show: "Chunk X of Y"
8. [ ] Should show estimated time
9. [ ] When complete, progress section should hide

**Expected Result:**
- ✅ Progress bar visible for texts >10k chars
- ✅ Percentage updates smoothly
- ✅ Status text updates ("Preparing chunks...", "Processing...", "Combining...")
- ✅ Estimated time displayed
- ✅ Auto-hide when done

**Quick Large Text Generator:**
```javascript
// Run in browser console:
const largeText = "Тест текст для проверки прогресс бара. ".repeat(500);
document.getElementById('text').value = largeText;
console.log('Text length:', largeText.length);
```

---

## 📱 Responsive Design Test Matrix

| Device | Width | Test Result |
|--------|-------|-------------|
| iPhone SE | 375px | [ ] Pass |
| iPhone 14 Pro | 393px | [ ] Pass |
| iPad Mini | 768px | [ ] Pass |
| iPad Pro | 1024px | [ ] Pass |
| Desktop | 1920px | [ ] Pass |

**What to check:**
- [ ] All buttons ≥44px on mobile
- [ ] Text readable without zoom
- [ ] No horizontal scroll
- [ ] Voice grid adjusts (4→2 columns)
- [ ] Accordions work smoothly

---

## 🎨 Visual Regression Tests

**Before/After Screenshots:**

### Desktop View
- [ ] Screenshot: Initial load (accordion closed)
- [ ] Screenshot: Accordion expanded
- [ ] Screenshot: Tooltip visible
- [ ] Screenshot: Error message displayed

### Mobile View (iPhone 14 Pro)
- [ ] Screenshot: Initial load
- [ ] Screenshot: Accordion controls
- [ ] Screenshot: Auto-Detect button

**Compare with original design** (if available)

---

## ⚡ Performance Tests

**Page Load:**
- [ ] Page loads in <2 seconds
- [ ] No console errors (except favicon 404)
- [ ] No layout shift (CLS)

**Accordion Animation:**
- [ ] Smooth 60fps transition
- [ ] No janky frames
- [ ] Instant response on click

**Tooltip:**
- [ ] Appears instantly on hover
- [ ] No text reflow
- [ ] Positioned correctly

---

## ✅ Final Checklist

**All Features Working:**
- [ ] ✅ Advanced Settings Accordion
- [ ] ✅ Tooltips with explanations
- [ ] ✅ Mobile optimization (44px targets)
- [ ] ✅ Auto-Detect Language button
- [ ] ✅ Enhanced error messages
- [ ] ✅ Progress bar (for large texts)

**Cross-Browser:**
- [ ] Chrome/Edge (Chromium)
- [ ] Safari (WebKit)
- [ ] Firefox (Gecko)
- [ ] iOS Safari (Mobile)

**Accessibility (Bonus):**
- [ ] Tab navigation works
- [ ] Focus visible on buttons
- [ ] Tooltips readable (contrast)
- [ ] Error messages announced (if screen reader available)

**Tests Passing:**
- [ ] `pytest tests/ -v` → 129/129 passed ✅

---

## 🐛 Known Issues (if any)

**Non-Critical:**
- [ ] Favicon 404 (not related to UX improvements)
- [ ] Audioop deprecation warning (Python 3.13+)

**Critical (should be empty):**
- [ ] None

---

## 📝 Test Report Template

**Tested by:** _____________  
**Date:** _____________  
**Browser:** _____________  
**Device:** _____________  

**Results:**
- Accordion: ✅ / ❌
- Tooltips: ✅ / ❌
- Mobile: ✅ / ❌
- Auto-Detect: ✅ / ❌
- Errors: ✅ / ❌
- Progress: ✅ / ❌

**Notes:**
_____________________________________________
_____________________________________________
_____________________________________________

**Overall: PASS / FAIL**

---

## 🎓 Demo Script for Coursework Defense

**1. Show Problem (2 min)**
- "Look at all these settings visible at once - cognitive overload"
- "Hover over LPCM - no explanation, confusing"
- "Try on mobile - buttons too small"

**2. Show Solution (3 min)**
- "Click accordion - complex settings hidden"
- "Hover tooltips - instant explanations"
- "Mobile view - 44px targets, easy to use"
- "Auto-Detect - one click language detection"
- "Network error - friendly message with emoji"

**3. Show Tests (1 min)**
- "All 129 tests passing - no regressions"
- "Backward compatible - no breaking changes"

**4. Explain Architecture (2 min)**
- "Vanilla JS - no over-engineering"
- "Pure CSS tooltips - no JS needed"
- "Responsive design - mobile-first approach"
- "KISS principle - simple and effective"

**Total: 8 minutes**

---

**Good luck on your coursework defense! 🎓✨**
