PROJECT: UFC AI Fight Predictor

Act as a senior Python developer, Machine Learning engineer, and UI/UX designer.

I want you to develop a complete, functional Python application called UFC AI Fight Predictor.

1. Project objective

Create an interactive application that uses Machine Learning to estimate the probability of a UFC fighter winning their next fight.

The application must demonstrate how Machine Learning can analyze historical fighter statistics, identify patterns, and use those patterns to estimate the probability of future outcomes.

This is an educational demonstration, not a betting system.

2. Visual design

Create a professional, modern sports analytics dashboard.

Design requirements:

* Dark black and charcoal background.
* UFC-inspired visual identity, without copying official branding.
* Red and white accents.
* Modern typography.
* Professional data visualization.
* Smooth and intuitive user experience.
* Responsive layout.

The interface should look like a real sports analytics product, not a basic school project.

3. Main functionality

The user must be able to:

1. Select Fighter A.
2. Select Fighter B.
3. View their individual statistics.
4. Compare their performance.
5. Generate a fight prediction.
6. See the estimated probability of each fighter winning.

Display:

* Fighter names.
* Wins and losses.
* Knockout wins.
* Submission wins.
* Significant strikes per minute.
* Takedown accuracy.
* Takedown defense.
* Striking accuracy.
* Average fight duration.

4. Machine Learning

Implement an actual Machine Learning model using Python and scikit-learn.

Requirements:

* Use historical UFC fight data.
* Clean and preprocess the dataset.
* Create meaningful features from fighter statistics.
* Train and evaluate the model.
* Avoid data leakage by ensuring that only information available before each fight is used.
* Use a chronological training and testing split.
* Compare at least two models, such as Logistic Regression and Random Forest.
* Select the best-performing model based on evaluation metrics.
* Generate calibrated win probabilities if possible.

The application must distinguish between actual historical data and demonstration data.

If a real dataset is unavailable, create a clearly labeled synthetic dataset for demonstration purposes. Never present fabricated statistics as real UFC records.

5. Prediction visualization

After selecting two fighters, display:

* Fighter A win probability.
* Fighter B win probability.
* A visual probability comparison.
* The most influential factors behind the prediction.
* A short, easy-to-understand explanation of why the model favors one fighter.

The two win probabilities should sum to 100%, assuming a two-outcome prediction.

Clearly explain that the model estimates probabilities, not guaranteed outcomes.

6. Explainable AI

Include a section called “Why does the AI predict this?”

Explain the most influential factors in simple language.

For example:

* Better striking accuracy.
* Higher takedown defense.
* More experience.
* Historical performance against comparable opponents.

Do not claim a factor caused the prediction unless supported by the model analysis.

7. Technologies

Use:

* Python.
* Pandas.
* NumPy.
* Scikit-learn.
* Streamlit.
* Plotly.
* Joblib.

Organize the application into clean, modular files.

8. Deliverables

Generate:

* Complete Python source code.
* requirements.txt.
* Dataset or dataset preparation instructions.
* Model training script.
* Application entry point.
* README with installation and execution instructions.

The project must be runnable locally.

9. Presentation requirements

The application will be demonstrated live during an English-language presentation.

Prioritize:

* Immediate visual impact.
* Simple interactions.
* Clear predictions.
* Understandable explanations.
* Fast execution.

Do not overload the interface with technical terminology.

The central message must be:

“Machine Learning learns from historical data, identifies patterns, and uses those patterns to estimate the probability of future outcomes.”

Build the complete project, not just a prototype or pseudocode.