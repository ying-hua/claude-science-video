# Featured video prompt (about 5 minutes)

Send the whole block below to Claude Code and replace the last line with your topic. You can follow the topic with your own hook, acts and key scenes, or leave them out.
Edit anything in square brackets to fit your case, and delete any section you don't need.

---

Make a polished science explainer video. The topic is at the end. Work in a new subfolder of the current directory. Captions, on-screen text, the title and the description are all in English.

**1. Content and visuals**
- About 5 minutes long. The animation must be beautiful and clear, with sound effects. Easy to follow, starting simple and going deeper.
- Include at least one moment that gives people goosebumps: awe, wonder, being moved, feeling inspired or seen.
- You can draw on the tools and methods of the science-video-kit skill, but don't lean on it completely when you have ideas of your own. Trying something new in visual style, story structure and sound is encouraged.
- Any hook, acts and key scenes attached to the topic are only a reference. Adjust them to your own plan.
- The opening decides everything: viewers who aren't interested within 2 seconds swipe away.
  - Frame 1 shows the most striking result or spectacle (the ending, the odd phenomenon, the most beautiful shot). Don't open on background, a title card or a black screen.
  - Within the first 2 seconds, raise a question that makes people want to know why. Then go back and explain it step by step.
- Where real photos or footage exist (a black hole image, astronomy or microscope photos, portraits of historical figures, photos of real objects), use them instead of redrawing a diagram. Download a version that is free to use from an official or reliable source (the institution's site, NASA/ESO, Wikimedia Commons), keep it in its own folder inside the subfolder, and credit it in a corner of the frame as the licence requires. Draw it yourself only when no usable photo can be found, and label the drawing "Illustration".

**2. Captions and copy** (the description follows the same rules)
- Write the way you'd talk to a friend. Use contractions and short sentences.
- Keep each caption to one line that fits the frame, about 12 words at most. Split longer thoughts into two captions.
- Keep maths symbols, equals signs, inequality signs and formulas out of caption sentences.
  - Don't write: "Green = longest loop ≤ 50, red = a loop over 50"
  - Write: "Green means the longest loop has 50 boxes or fewer. Red means one loop is longer than 50."
  - A formula worth showing can appear on its own as a visual element.
- Don't write slogan lines built on neat parallels. Nobody talks like that.
  - Don't write: "The virus didn't pick the icosahedron. Thrift picked it for the virus."
  - Write: "Honestly, the virus had no choice. Its genome is so short, this is the only shell it can build."
- Don't clip sentences into telegraph style to save space, in captions or in small on-screen labels.
  - Don't write: "Next same, original same"
  - Write: "If the next number is the same, the original number was the same too."

**3. Sound**
- Music: [my music file is `bgm.mp3`. Play it from the start, don't skip the intro to cut into the middle. If the video is shorter than the track, trim the end and fade out.]
  If no music file is named, or the file doesn't exist, generate a track the same length as the video with `vk_music.py`. Pick the style to suit the content and shape the energy curve to the picture: fullest under the climax, pulled back under the quiet "aha" moment.
- No long, shrill sounds in the effects: sustained high sine tones, screeches, high-pitched hums, and long bell or chime tails with long reverb are all out. Short notification-style sounds are fine. Any sustained effect must be low and soft, with the highs rolled off and a fade at both ends. When done, run `vk_scan.py whine` and `vk_scan.py ring` on the effects bus.

**4. Thumbnails**
1. Make a 16:9 thumbnail at 1920×1080: `out/cover_16x9.png`. If the video is vertical, also make a 9:16 cover at 1080×1920: `out/cover_9x16.png`.
2. On the 16:9 thumbnail the bottom-right corner is covered by the duration badge. Put no text there: horizontally 78%–100%, vertically 82%–100%.
3. Profile grids crop a 9:16 cover to roughly 3:4, cutting off the top and bottom. Put no text in the top 15% or the bottom 15%.
4. After rendering, check with `text_in_zones` that those areas hold no text.
5. Use few words in large type. The thumbnail must still read at the size of a phone tile.

**5. Title and description** (send them to me in the chat and write them to `out/title.txt`)
- Title: 60 characters or fewer so it isn't cut off, with the most important words first. The hard limit is 100 characters.
- Description: a short paragraph of 2–4 sentences, then 3–5 #hashtags[, the first being #MySeriesName]. If you used music I supplied, name the track in the description.

**6. Resources**
Other programs may be rendering at the same time. Choose the number of render workers from the free memory and GPU memory, and wait if resources are short.

**7. Script archive**
When finished, save the full script to `out/script.md` (utf-8), in this order:
1. Title and running time.
2. Every caption in order of appearance, each with its approximate time (such as `[00:12]`). Use the final wording from the finished video, not a draft.
3. The main on-screen text (headlines, bullet cards, number labels), listed in order of appearance.
4. The description, identical to the one sent to me.

**8. In your final reply, give me**
The subfolder name, the video path, the running time, the thumbnail paths, the title, the description, the script path, and whether the music was my file or generated (for generated music, state the style and seed).

Topic: (your topic, optionally with a hook, acts and key scenes)
