# Ashwas AI demo

1. Open /try in the sandbox. Select “2. AMBER: wrong antibiotic for fast breathing” under Scenario. Click Next step once. Pause before approval.
2. On the Village doctor phone open “See how Ashwas decided” below the AMBER SMS. Check the actual reader shown. Expand “Extracted fields and offline comparison”. Point to age 3 and respiratory rate 48.
3. Show the Rules step and the breathing-rate row from the WHO IMCI chart booklet, PDF page 6. This source supports the age-specific breathing comparison only. Show the checker and the draft awaiting review.
4. Click Ashwas Doctor, sign in as a sandbox doctor and select the matching five-letter case in the review queue. Open “How Ashwas decided”. Leave the plan unchanged.
5. In a separate admin session open /admin and choose AI activity. On /admin/ai show the case library report, then filter activity by AMBER. The public sandbox report is /try/ai-report.
6. Use the values on screen. The December 13 run covered 162 messages from 42 source groups. Three extractions used Gemini and 159 used the offline reader. The mixed run and offline baseline matched 68 of 68 RED labels. These are unreviewed regression examples. Avoid claims about clinical accuracy or Gemini-only recall.
