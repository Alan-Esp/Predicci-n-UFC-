# Presentation Guide: UFC AI Fight Predictor

A 10–12 minute English presentation with a live demo. Each section has key points (for slides)
and a short **speaking script** in clear, intermediate English. All numbers are real results
from this project (see `reports/evaluation/MODEL_REPORT.md`).

**Before you start:** run `.venv\Scripts\streamlit run app.py`, open the app in the browser, and
check that "Real historical data" shows in the header. Close other tabs. Zoom the browser to
110–125% so the room can read it.

**Timing plan:** sections 1–3 (2 min) · 4–6 (2.5 min) · 7–8 (2 min) · 9–10 live demo (3 min) ·
11–12 (1.5 min).

---

## 1. Project introduction

**Key points:** project name · what it does · it is educational, not for betting.

> "Hello everyone. Today I'm going to present my project, the **UFC AI Fight Predictor**. It's
> a web application that uses Machine Learning to estimate which fighter is more likely to win a
> UFC fight. It doesn't tell you the future. It gives you a probability, a chance, and it
> explains why. It's an educational project, so it's not for betting."

## 2. Problem statement

**Key points:** fights are hard to predict · people guess with opinions · can data help?

> "Mixed martial arts is very unpredictable. One punch can change everything. Fans and experts
> usually make predictions based on opinions or feelings. So my question was: **can a computer
> learn from thousands of past fights and make a fair, data-based estimate?** And just as
> important, can it explain its answer in a way that normal people understand?"

## 3. Why Machine Learning is useful here

**Key points:** too much data for a person · finds patterns · gives probabilities.

> "There are thousands of fights and dozens of statistics for every fighter. No person can
> compare all of that at the same time. Machine Learning is good at this. It looks at many
> examples from the past and finds **patterns**, for example which differences between two
> fighters usually go together with winning. Then it uses those patterns to estimate the
> **probability** of a future result. That's the main idea of my project: Machine Learning
> learns from historical data, identifies patterns, and uses those patterns to estimate the
> probability of future outcomes."

## 4. Dataset explanation

**Key points:** 9,013 real fights · 1994–2026 · 2,775 fighters · public source.

> "I used **real data**. Nothing is invented. The data comes from ufcstats.com, the official
> statistics website, through a public dataset on GitHub. It has **9,013 fights**, from 1994
> to November 2026, and **2,775 fighters**. For every round we have numbers like strikes landed,
> takedowns and control time. I always download the same version of the data, so the results
> can be repeated."

## 5. Data preprocessing

**Key points:** cleaning · same fighter, different spellings · a hidden problem found.

> "Real data is messy, so the first big job was cleaning. Some fighters had two spellings of
> their name, some fights were listed twice, and some values were missing. I wrote automatic
> checks for all of this. I also found a **hidden problem**: the order of the names in the data
> gives away the winner. Before 2010, the first name was the winner 100% of the time! If the
> computer saw that order, it would be cheating. So my app puts the two fighters in a random,
> fixed order instead."

## 6. Feature engineering

**Key points:** statistics built only from earlier fights · 29 stats per fighter · comparing A vs B.

> "Next, I turned the fights into numbers the computer can learn from. These are called
> features. For every fighter I calculated **29 statistics**: win rate, knockouts, strikes per
> minute, takedown defense, age, reach, recent form, and more. The most important rule is
> this: **for each fight, I only used fights that happened before it**. If you use information
> from the future, your results look amazing but they are fake. I wrote tests that prove the
> future is never used. Then, for each fight, the computer looks at the **difference** between
> the two fighters."

## 7. Models compared

**Key points:** Logistic Regression vs Random Forest · trained on old fights, checked on newer ones.

> "I compared two models. The first is **Logistic Regression**, a simple model that gives every
> factor a weight. The second is a **Random Forest**, which combines hundreds of decision trees.
> I trained them on fights from 2005 to 2021, about 5,800 fights. Then I used 2022 and 2023 to
> choose the best one. The Random Forest was not better, so I chose the Logistic Regression,
> because it is just as good and it can explain every prediction exactly."

## 8. Model evaluation

**Key points:** tested once on 1,513 new fights · 64.8% correct · coin flip ≈ 50% · confidence is honest.

> "To test it fairly, I kept the most recent fights, from **2024 to 2026**, completely hidden
> until the end. That's 1,513 fights the model had never seen. The model picked the winner
> **64.8%** of the time. A coin flip gets about 50%. Sixty-five percent may not sound perfect,
> but fights are very uncertain, and this is in the normal range for this kind of prediction.
> Also, the probabilities are honest: when the model said a fighter was a **strong favorite**,
> that fighter won **84%** of the time."

*(Optional: show `reports/evaluation/figures/calibration_curves.png` or the "Model & data" tab.)*

## 9. Prediction demonstration (live)

**Steps:**
1. In **Search Fighter A**, type `makhachev` and press **Enter**.
2. In **Search Fighter B**, type `belal` and press **Enter**.
3. Scroll through the fighter cards and the comparison bars.
4. Click **Generate prediction**. The result is Makhachev **80.5%**, Belal **19.5%**, "Strong favorite".
5. Optional: swap the fighters to show that the result reverses exactly. Or type a misspelled name such as `conor mcgreggor` to show the "Did you mean…?" feature.

> "Now let me show you the app. I'll search for Islam Makhachev… and Belal Muhammad. Here you
> can see their real UFC records and statistics side by side. Red is Fighter A, blue is
> Fighter B. Now I click **Generate prediction**… The model gives Makhachev about **80%** and
> Belal about **20%**. The two numbers always add up to 100%. And under the result, the app
> tells us how reliable this level of confidence was in the test."

*Backup plan if something fails:* the screenshots in `presentation/remotion_kit/assets/screenshots/`
show the same demo.

## 10. Explainable AI

**Key points:** "Why does the AI predict this?" · real values · associations, not causes.

> "A prediction alone is not enough. People want to know **why**. So the app has a section
> called **'Why does the AI predict this?'**. For this fight, the model leans toward Makhachev
> on three main factors: he **absorbs fewer strikes per minute**, has **more submission wins**,
> and has a **higher rating against strong opponents**. But it's fair: it also shows
> that Belal **lands more strikes**, which helps him. These explanations are calculated exactly
> from the model, with the fighters' real numbers. And the app is careful with its words: it
> says these are **associations from past fights, not proof of cause**."

## 11. Limitations

**Key points:** only UFC fights · no injuries or game plans · ~65% is not certainty · not for betting.

> "Of course, my project has limitations. It only knows UFC fights, so a new fighter with
> little UFC history is hard to judge. It doesn't know about injuries, weight cuts or game
> plans. It's right about 65% of the time, so it is often wrong too. That's why it gives
> **chances, not guarantees**. And it is an educational tool, not a betting system."

## 12. Final conclusion

**Key points:** what was built · what I learned · central message.

> "To conclude: I built a complete Machine Learning application, from real data to a
> prediction you can understand. The most important lessons for me were: be honest with the
> data, **never use the future**, test everything, and explain the results clearly. Machine
> Learning learns from historical data, identifies patterns, and uses those patterns to
> estimate the probability of future outcomes. Thank you very much. Are there any questions?"

---

## Likely questions and short answers

| Question | Answer |
|----------|--------|
| "Can I use it to bet?" | "No. It's educational, and 65% accuracy means it is often wrong." |
| "Why not 90% accuracy?" | "Fights are very random. If a model gets 90%, it's usually cheating with future information. I tested that mine doesn't." |
| "Where does the data come from?" | "From ufcstats.com, the official UFC statistics site, through a public dataset." |
| "What is the most important factor?" | "It depends on the fight. In general, experience, grappling, striking defense and age matter most, but the app shows the real factors for each fight." |
| "Why Logistic Regression and not something more complex?" | "The Random Forest was not more accurate, and Logistic Regression can explain each prediction exactly." |
| "What if a fighter has no data?" | "The app tells you: it warns about limited history or missing values and treats missing values as equal." |

## Useful vocabulary

- **probability / chance:** how likely something is (80% = 8 out of 10)
- **pattern:** something that repeats in the data
- **feature:** a number that describes a fighter or a fight
- **to train a model:** to let the computer learn from examples
- **test set:** data hidden from the model, used only to check it at the end
- **data leakage:** when the model accidentally sees information it shouldn't have (like the future)
- **favorite / underdog:** the fighter more likely / less likely to win
