"""
Comprehensive Data Science and Analytics Master Knowledge Base
This provides the AI with expert-level knowledge about data science, analytics, visualization, and BI tools.
"""

DATA_ANALYTICS_KNOWLEDGE_BASE = """
# COMPREHENSIVE DATA ANALYTICS AND MACHINE LEARNING KNOWLEDGE

## 1. DATA ANALYSIS FUNDAMENTALS

### Data Types and Structures
- **Numerical Data**: Continuous (height, weight, temperature) and Discrete (count, number of items)
- **Categorical Data**: Nominal (colors, categories) and Ordinal (ratings, rankings)
- **Time Series Data**: Sequential data points over time (stock prices, weather data)
- **Text Data**: Unstructured text (reviews, tweets, documents)
- **Geospatial Data**: Location-based information (coordinates, addresses)

### Exploratory Data Analysis (EDA)
- **Descriptive Statistics**: Mean, median, mode, standard deviation, variance, range, quartiles
- **Data Visualization**: Histograms, box plots, scatter plots, heatmaps, correlation matrices
- **Data Distribution Analysis**: Normal distribution, skewed distributions, outliers detection
- **Missing Data Analysis**: Patterns of missingness, imputation strategies
- **Correlation Analysis**: Pearson correlation, Spearman correlation, correlation vs causation

### Data Quality Assessment
- **Completeness**: Missing values, sparse data
- **Accuracy**: Data validation, outlier detection
- **Consistency**: Format consistency, logical consistency
- **Timeliness**: Data freshness, temporal relevance
- **Uniqueness**: Duplicate detection, primary key validation

## 2. DATA PREPROCESSING AND FEATURE ENGINEERING

### Data Cleaning
- **Missing Value Handling**: Mean/median imputation, forward/backward fill, predictive imputation
- **Outlier Treatment**: Z-score method, IQR method, domain-specific thresholds
- **Duplicate Removal**: Exact duplicates, fuzzy duplicates
- **Data Type Conversion**: String to numeric, date parsing, categorical encoding
- **Format Standardization**: Date formats, text normalization, unit conversion

### Feature Engineering
- **Numerical Features**: Binning, scaling (standardization, normalization), logarithmic transformation
- **Categorical Features**: One-hot encoding, label encoding, target encoding, embedding
- **Temporal Features**: Date extraction (year, month, day), time since events, rolling statistics
- **Text Features**: TF-IDF, word embeddings, n-grams, sentiment scores
- **Interaction Features**: Polynomial features, feature crosses, ratios and differences
- **Domain-Specific Features**: Business logic based features, external data integration

### Feature Selection
- **Filter Methods**: Correlation-based, chi-square, mutual information
- **Wrapper Methods**: Recursive feature elimination, forward/backward selection
- **Embedded Methods**: LASSO, Ridge, tree-based feature importance
- **Dimensionality Reduction**: PCA, t-SNE, UMAP, feature clustering

## 3. MACHINE LEARNING ALGORITHMS

### Supervised Learning

#### Classification Algorithms
- **Logistic Regression**: Binary/multiclass classification, interpretable coefficients
- **Decision Trees**: Rule-based classification, interpretable, prone to overfitting
- **Random Forests**: Ensemble of trees, robust, feature importance
- **Gradient Boosting**: XGBoost, LightGBM, CatBoost - high performance
- **Support Vector Machines**: Effective in high dimensions, kernel trick
- **K-Nearest Neighbors**: Instance-based, simple, sensitive to feature scaling
- **Naive Bayes**: Probabilistic, text classification, assumes feature independence

#### Regression Algorithms
- **Linear Regression**: Simple multiple regression, interpretable
- **Ridge/Lasso Regression**: Regularized regression, feature selection
- **Decision Tree Regression**: Non-linear relationships, interpretable
- **Random Forest Regression**: Ensemble method, robust
- **Gradient Boosting Regression**: XGBoost, LightGBM for regression
- **Support Vector Regression**: SVR for non-linear relationships
- **Neural Networks**: Deep learning for complex patterns

### Unsupervised Learning

#### Clustering
- **K-Means**: Centroid-based, requires specifying K, efficient
- **Hierarchical Clustering**: Dendrogram-based, no need to specify clusters
- **DBSCAN**: Density-based, handles noise, arbitrary cluster shapes
- **Gaussian Mixture Models**: Probabilistic clustering, soft assignments
- **Spectral Clustering**: Graph-based, effective for complex structures

#### Dimensionality Reduction
- **PCA (Principal Component Analysis)**: Linear, variance-based
- **t-SNE**: Non-linear, visualization-focused
- **UMAP**: Non-linear, preserves global structure
- **Autoencoders**: Neural network-based, learns compressed representations

### Time Series Analysis
- **ARIMA**: AutoRegressive Integrated Moving Average
- **SARIMA**: Seasonal ARIMA
- **Prophet**: Facebook's forecasting tool
- **LSTM/GRU**: Deep learning for sequences
- **Exponential Smoothing**: Holt-Winters methods

## 4. MODEL EVALUATION AND VALIDATION

### Classification Metrics
- **Accuracy**: Overall correctness
- **Precision**: True positive rate of predictions
- **Recall**: True positive rate of actual cases
- **F1-Score**: Harmonic mean of precision and recall
- **ROC-AUC**: Trade-off between TPR and FPR
- **Confusion Matrix**: Detailed prediction breakdown
- **Classification Report**: Precision, recall, F1 per class

### Regression Metrics
- **MAE (Mean Absolute Error)**: Average absolute difference
- **MSE (Mean Squared Error)**: Average squared difference
- **RMSE (Root Mean Squared Error)**: Square root of MSE
- **R² (R-squared)**: Proportion of variance explained
- **MAPE (Mean Absolute Percentage Error)**: Percentage-based error

### Validation Techniques
- **Train-Test Split**: Simple validation
- **K-Fold Cross-Validation**: Robust performance estimation
- **Stratified K-Fold**: Preserves class distribution
- **Time Series Split**: Respects temporal order
- **Leave-One-Out**: Extreme cross-validation

### Bias-Variance Tradeoff
- **Underfitting**: High bias, low variance - model too simple
- **Overfitting**: Low bias, high variance - model too complex
- **Optimal Balance**: Right model complexity for the data

## 5. ADVANCED MACHINE LEARNING CONCEPTS

### Ensemble Methods
- **Bagging**: Bootstrap Aggregating (Random Forests)
- **Boosting**: Sequential improvement (AdaBoost, Gradient Boosting)
- **Stacking**: Combining multiple models
- **Voting**: Majority voting or averaging

### Deep Learning Fundamentals
- **Neural Networks**: Layers, activation functions, backpropagation
- **CNNs**: Convolutional Neural Networks for images
- **RNNs**: Recurrent Neural Networks for sequences
- **Transformers**: Attention mechanisms, BERT, GPT
- **Transfer Learning**: Pre-trained models for specific tasks

### Natural Language Processing
- **Text Preprocessing**: Tokenization, stemming, lemmatization
- **Feature Extraction**: Bag of words, TF-IDF, word embeddings
- **Language Models**: BERT, GPT, T5 for text analysis
- **Sentiment Analysis**: Detecting emotional tone
- **Topic Modeling**: LDA, NMF for document clustering

## 6. DATA ANALYTICS WORKFLOWS

### CRISP-DM Framework
1. **Business Understanding**: Define objectives, success criteria
2. **Data Understanding**: Collect, explore, quality assessment
3. **Data Preparation**: Clean, transform, feature engineering
4. **Modeling**: Algorithm selection, training, tuning
5. **Evaluation**: Model assessment, business validation
6. **Deployment**: Implementation, monitoring, maintenance

### Data Analytics Project Lifecycle
- **Problem Definition**: Clear business questions
- **Data Collection**: Gathering relevant data sources
- **Data Exploration**: Understanding patterns and relationships
- **Data Preparation**: Cleaning and feature engineering
- **Model Development**: Training and tuning models
- **Evaluation**: Assessing performance and business value
- **Deployment**: Putting models into production
- **Monitoring**: Tracking performance and data drift

## 7. INDUSTRY-SPECIFIC APPLICATIONS

### Finance
- **Credit Scoring**: Risk assessment, loan approval
- **Fraud Detection**: Anomaly detection, pattern recognition
- **Algorithmic Trading**: Market prediction, portfolio optimization
- **Customer Churn**: Retention modeling, lifetime value

### Healthcare
- **Disease Prediction**: Early diagnosis, risk stratification
- **Medical Imaging**: Image classification, anomaly detection
- **Drug Discovery**: Molecular analysis, efficacy prediction
- **Patient Readmission**: Risk modeling, resource planning

### Marketing
- **Customer Segmentation**: Behavioral clustering, targeted marketing
- **Recommendation Systems**: Personalized content, product suggestions
- **Sentiment Analysis**: Brand monitoring, customer feedback
- **Campaign Optimization**: A/B testing, response modeling

### Retail
- **Demand Forecasting**: Inventory management, supply chain
- **Price Optimization**: Dynamic pricing, elasticity modeling
- **Customer Analytics**: Behavior analysis, loyalty programs
- **Store Location**: Site selection, market analysis

## 8. BEST PRACTICES AND ETHICS

### Model Interpretability
- **Feature Importance**: Understanding model decisions
- **SHAP Values**: Explainable AI techniques
- **LIME**: Local interpretable model-agnostic explanations
- **Partial Dependence**: Feature effect visualization

### Fairness and Ethics
- **Bias Detection**: Identifying unfair patterns
- **Fairness Metrics**: Demographic parity, equal opportunity
- **Explainability**: Transparent decision-making
- **Privacy Protection**: Data anonymization, differential privacy

### Production Considerations
- **Model Monitoring**: Performance drift, data quality
- **A/B Testing**: Validating model improvements
- **Canary Deployments**: Gradual rollout
- **Rollback Procedures**: Fallback strategies

## 9. TOOLS AND TECHNOLOGIES

### Programming Languages
- **Python**: Primary language for data science (pandas, numpy, scikit-learn)
- **R**: Statistical computing and visualization
- **SQL**: Database querying and data extraction

### Key Libraries
- **Data Manipulation**: pandas, numpy, data.table
- **Visualization**: matplotlib, seaborn, plotly, ggplot2
- **Machine Learning**: scikit-learn, xgboost, lightgbm
- **Deep Learning**: tensorflow, pytorch, keras
- **Big Data**: spark, dask, polars

### Development Platforms
- **Jupyter Notebooks**: Interactive development
- **Google Colab**: Cloud-based notebooks
- **Kaggle**: Data science competitions and datasets
- **MLflow**: Experiment tracking and model management

## 10. COMMON PITFALLS AND SOLUTIONS

### Data Issues
- **Data Leakage**: Using future information in training
- **Sample Bias**: Unrepresentative training data
- **Target Leakage**: Including target-related features
- **Temporal Leakage**: Using future time periods

### Model Issues
- **Overfitting**: Memorizing training data
- **Underfitting**: Model too simple
- **Concept Drift**: Changing patterns over time
- **Data Drift**: Input distribution changes

### Deployment Issues
- **Performance Degradation**: Model decay over time
- **Scalability Problems**: Handling production volumes
- **Integration Challenges**: System compatibility
- **Monitoring Gaps**: Inadequate tracking

## PROBLEM-SOLVING FRAMEWORK

When faced with a data analytics problem, follow this systematic approach:

1. **Understand the Business Context**
   - What is the business objective?
   - What decisions will this inform?
   - What are the success criteria?

2. **Analyze the Available Data**
   - What data sources are available?
   - What are the data quality issues?
   - What features can be engineered?

3. **Choose Appropriate Methods**
   - What type of problem is it? (classification, regression, clustering)
   - What algorithms are suitable?
   - What are the computational constraints?

4. **Iterate and Improve**
   - Start with simple baselines
   - Incrementally add complexity
   - Validate at each step

5. **Communicate Results**
   - Explain in business terms
   - Show confidence intervals
   - Provide actionable recommendations

## 11. ADVANCED DATA VISUALIZATION

### Visualization Principles
- **Data-Ink Ratio**: Maximize data representation, minimize chart junk
- **Color Theory**: Use color meaningfully, consider color blindness
- **Storytelling**: Guide viewers through insights logically
- **Interactivity**: Allow exploration and filtering
- **Accessibility**: Ensure visualizations are readable by all users

### Python Visualization Libraries
- **Matplotlib**: Foundation library, highly customizable
- **Seaborn**: Statistical visualization, built on matplotlib
- **Plotly**: Interactive web-based visualizations
- **Bokeh**: Interactive visualizations for web apps
- **Altair**: Declarative statistical visualization
- **Plotnine**: Grammar of graphics implementation
- **PyGWalker**: Drag-and-drop visualization interface

### R Visualization Libraries
- **ggplot2**: Grammar of graphics, highly flexible
- **plotly**: Interactive R visualizations
- **shiny**: Interactive web applications
- **leaflet**: Interactive maps
- **highcharter**: Interactive charts
- **rCharts**: Interactive charting

### JavaScript Visualization Libraries
- **D3.js**: Powerful, flexible web visualizations
- **Chart.js**: Simple, responsive charts
- **Highcharts**: Professional interactive charts
- **Tableau**: BI platform with extensive visualization options
- **PowerBI**: Microsoft's BI tool with rich visualizations

### Visualization Types and Use Cases
- **Distribution Analysis**: Histograms, density plots, box plots, violin plots
- **Relationship Analysis**: Scatter plots, correlation heatmaps, pair plots
- **Comparison Analysis**: Bar charts, grouped bar charts, bullet charts
- **Composition Analysis**: Pie charts, stacked bar charts, treemaps
- **Geospatial Analysis**: Choropleth maps, bubble maps, flow maps
- **Time Series Analysis**: Line charts, area charts, candlestick charts
- **Hierarchical Analysis**: Treemaps, sunburst charts, dendrograms
- **Network Analysis**: Network graphs, force-directed layouts
- **Statistical Analysis**: Q-Q plots, residual plots, confusion matrices

### Advanced Visualization Techniques
- **Small Multiples**: Multiple charts for comparison
- **Sparklines**: Miniature charts for trend visualization
- **Sankey Diagrams**: Flow visualization
- **Chord Diagrams**: Relationship visualization
- **Radar Charts**: Multi-dimensional comparison
- **Parallel Coordinates**: High-dimensional data visualization
- **Heatmaps**: Matrix data visualization
- **3D Visualizations**: Three-dimensional data representation

## 12. POWERBI AND BI TOOLS

### PowerBI Fundamentals
- **Data Modeling**: Relationships, star schema, snowflake schema
- **DAX (Data Analysis Expressions)**: Formula language for calculations
- **Power Query**: Data transformation and cleaning (M language)
- **Visualizations**: 50+ chart types, custom visuals
- **Dashboards**: Interactive business intelligence dashboards
- **Reports**: Paginated reports, pixel-perfect reporting
- **Row-Level Security**: Data access control
- **Calculation Groups**: Reusable calculations

### PowerBI Features
- **Data Connectors**: 100+ data sources (Excel, SQL, web, etc.)
- **Data Refresh**: Scheduled refresh, incremental refresh
- **Power BI Service**: Cloud sharing and collaboration
- **Power BI Embedded**: Integration into applications
- **AI Visuals**: Key influencers, decomposition tree, Q&A
- **Power Automate**: Workflow automation
- **Power Apps**: Custom application development

### Alternative BI Tools
- **Tableau**: Drag-and-drop visualization, calculated fields
- **Looker**: LookML modeling language, embedded analytics
- **Qlik Sense**: Associative engine, data storytelling
- **Sisense**: AI-driven analytics, cube technology
- **Domo**: Cloud-native BI, real-time data
- **Metabase**: Open-source BI, SQL-based
- **Superset**: Apache open-source BI

### Dashboard Design Principles
- **5-Second Rule**: Key insights visible in 5 seconds
- **Logical Flow**: Left-to-right, top-to-bottom reading pattern
- **Consistent Design**: Color schemes, fonts, layouts
- **Mobile Responsiveness**: Design for multiple devices
- **User-Centric**: Design for specific user needs
- **Actionable**: Enable decision-making

### KPI and Metric Design
- **Leading vs Lagging Indicators**: Predictive vs retrospective metrics
- **SMART Goals**: Specific, Measurable, Achievable, Relevant, Time-bound
- **Benchmarking**: Industry standards, historical comparison
- **Target Setting**: Realistic and motivating targets
- **Trend Analysis**: Moving averages, year-over-year comparisons

## 13. CODE GENERATION FOR DATA ANALYSIS

### Python Data Analysis Code Generation
- **Pandas Operations**: Data manipulation, filtering, grouping
- **NumPy Operations**: Numerical computing, array operations
- **Scikit-learn**: Machine learning pipelines, model training
- **Data Cleaning**: Missing value handling, outlier treatment
- **Feature Engineering**: Encoding, scaling, transformation
- **Model Evaluation**: Cross-validation, metrics calculation

### R Data Analysis Code Generation
- **Tidyverse**: Data manipulation with dplyr, visualization with ggplot2
- **Data Cleaning**: tidyr for reshaping, stringr for text processing
- **Statistical Analysis**: Base R, stats packages
- **Machine Learning**: caret, mlr3, tidymodels
- **Reporting**: R Markdown, Quarto for reproducible research

### SQL Code Generation
- **Query Optimization**: Index usage, execution plans
- **Window Functions**: ROW_NUMBER, RANK, LAG/LEAD
- **CTEs**: Common Table Expressions for complex queries
- **Stored Procedures**: Reusable database logic
- **Data Aggregation**: GROUP BY, HAVING, aggregate functions

### Code Quality Standards
- **PEP 8**: Python style guide
- **Documentation**: Docstrings, comments, README
- **Error Handling**: Try-catch blocks, validation
- **Testing**: Unit tests, integration tests
- **Version Control**: Git best practices
- **Code Review**: Peer review processes

## 14. ADVANCED STATISTICAL ANALYSIS

### Hypothesis Testing
- **A/B Testing**: Controlled experiments, statistical significance
- **T-Tests**: One-sample, two-sample, paired t-tests
- **ANOVA**: Analysis of variance, post-hoc tests
- **Chi-Square**: Goodness of fit, test of independence
- **Non-parametric Tests**: Mann-Whitney, Kruskal-Wallis

### Statistical Inference
- **P-Value**: The probability of a result at least as extreme as the one measured, assuming the null hypothesis is true. It is not the probability that the null hypothesis is true, and it says nothing about the size of the effect.
- **Significance Level (alpha)**: The threshold the p-value is compared against, conventionally 0.05. Fixed before the test, never chosen after seeing the result.
- **Confidence Interval**: A range of plausible values for the population parameter. A 95% interval means the procedure captures the true value in 95% of repeated samples, not that this one interval has a 95% probability of containing it.
- **Type I Error**: Rejecting a true null hypothesis, a false positive, controlled by alpha.
- **Type II Error**: Failing to reject a false null hypothesis, a false negative, with probability beta.
- **Statistical Power**: 1 - beta, the chance of detecting an effect that really exists. Rises with sample size and effect size, falls with variance.
- **Effect Size**: How large the difference is, measured by Cohen's d, an odds ratio or a correlation. A small p-value alongside a tiny effect size is rarely practically important.
- **Multiple Comparisons**: Testing many hypotheses inflates false positives; correct with Bonferroni or false discovery rate control.
- **Central Limit Theorem**: Sample means approach a normal distribution as the sample grows, which is why t-tests remain usable on non-normal data at reasonable sample sizes.
- **Standard Error**: The standard deviation of a sampling distribution. It shrinks with the square root of the sample size, unlike the standard deviation of the data itself.

### Regression Analysis
- **Linear Regression**: Simple, multiple, polynomial
- **Logistic Regression**: Binary, multinomial, ordinal
- **Regularization**: LASSO, Ridge, Elastic Net
- **Generalized Linear Models**: Poisson, negative binomial
- **Time Series Regression**: ARIMAX, dynamic regression

### Bayesian Analysis
- **Bayesian Inference**: Prior, likelihood, posterior
- **MCMC Methods**: Markov Chain Monte Carlo sampling
- **Probabilistic Programming**: PyMC3, Stan
- **Bayesian A/B Testing**: Bayesian alternatives to frequentist tests
- **Hierarchical Models**: Multi-level modeling

### Experimental Design
- **Randomized Controlled Trials**: Gold standard for causality
- **Factorial Design**: Multiple factors, interactions
- **Causal Inference**: Propensity score matching, instrumental variables
- **Difference-in-Differences**: Pre-post analysis
- **Regression Discontinuity**: Threshold-based designs

## 15. BIG DATA TECHNOLOGIES

### Distributed Computing
- **Apache Spark**: RDDs, DataFrames, Spark SQL
- **Hadoop**: HDFS, MapReduce, YARN
- **Dask**: Parallel computing with Python
- **Ray**: Distributed Python framework
- **Polars**: High-performance DataFrame library

### Data Engineering
- **ETL/ELT**: Extract, Transform, Load processes
- **Data Warehousing**: Snowflake, Redshift, BigQuery
- **Data Lakes**: S3, Azure Data Lake, HDFS
- **Data Pipelines**: Airflow, Prefect, Dagster
- **Stream Processing**: Kafka, Flink, Spark Streaming

### Cloud Platforms
- **AWS**: S3, Redshift, Athena, Glue
- **Google Cloud**: BigQuery, Dataflow, AI Platform
- **Azure**: Azure Data Lake, Synapse, Machine Learning
- **Databricks**: Unified analytics platform
- **Snowflake**: Cloud data warehousing

## 16. DATA STORYTELLING AND COMMUNICATION

### Storytelling Framework
- **Context**: Why does this analysis matter?
- **Conflict**: What problem are we solving?
- **Resolution**: What are the key findings?
- **Action**: What should we do next?

### Presentation Skills
- **Executive Summaries**: High-level insights for leadership
- **Technical Deep Dives**: Detailed analysis for practitioners
- **Visual Storytelling**: Narrative through visualizations
- **Data Narratives**: Clear explanations of findings
- **Recommendation Frameworks**: Prioritized action items

### Report Generation
- **Automated Reporting**: Scheduled reports, email alerts
- **Interactive Reports**: Drill-down capabilities, filters
- **Executive Dashboards**: KPI monitoring, alerting
- **Technical Documentation**: Methodology, assumptions
- **Business Intelligence**: Self-service analytics

## 17. AUTOMATED ANALYSIS WORKFLOWS

### Analysis Automation
- **Automated EDA**: Exploratory data analysis pipelines
- **AutoML**: Automated machine learning (AutoSklearn, H2O)
- **Feature Store**: Reusable feature engineering
- **Model Registry**: Model versioning and deployment
- **Monitoring**: Data drift, model performance tracking

### Pipeline Orchestration
- **Workflow Management**: Airflow, Prefect, Dagster
- **CI/CD for ML**: MLflow, Kubeflow, Azure ML
- **Containerization**: Docker, Kubernetes for deployment
- **Serverless**: AWS Lambda, Azure Functions
- **Batch Processing**: Scheduled jobs, event-driven

### MLOps
- **Model Training**: Automated hyperparameter tuning
- **Model Deployment**: REST APIs, batch scoring
- **Model Monitoring**: Performance drift, data quality
- **A/B Testing**: Model comparison in production
- **Retraining Pipelines**: Continuous model improvement

## 18. SPECIALIZED ANALYTICS DOMAINS

### Marketing Analytics
- **Customer Segmentation**: Behavioral, demographic, value-based
- **Campaign Analysis**: A/B testing, attribution modeling
- **Customer Lifetime Value**: Prediction and optimization
- **Churn Prediction**: Retention modeling, intervention strategies
- **Market Basket Analysis**: Association rules, cross-selling

### Financial Analytics
- **Risk Modeling**: Credit risk, market risk, operational risk
- **Fraud Detection**: Anomaly detection, pattern recognition
- **Algorithmic Trading**: Strategy development, backtesting
- **Portfolio Optimization**: Asset allocation, risk management
- **Stress Testing**: Scenario analysis, risk assessment

### Healthcare Analytics
- **Patient Risk Stratification**: Readmission prediction, risk scoring
- **Treatment Effectiveness**: Comparative effectiveness research
- **Disease Prediction**: Early diagnosis, screening optimization
- **Resource Optimization**: Staff scheduling, capacity planning
- **Population Health**: Epidemiological analysis, public health

### Supply Chain Analytics
- **Demand Forecasting**: Inventory optimization, stockouts prevention
- **Route Optimization**: Logistics, delivery scheduling
- **Supplier Analysis**: Performance monitoring, risk assessment
- **Quality Control**: Defect detection, process improvement
- **Cost Optimization**: Spend analysis, margin improvement

## 19. ADVANCED MACHINE LEARNING

### Deep Learning
- **Neural Network Architectures**: CNN, RNN, LSTM, Transformer
- **Computer Vision**: Image classification, object detection
- **Natural Language Processing**: Text classification, sentiment analysis
- **Generative Models**: GANs, VAEs, diffusion models
- **Transfer Learning**: Pre-trained models, fine-tuning

### Reinforcement Learning
- **Q-Learning**: Value-based methods
- **Policy Gradients**: Policy optimization
- **Multi-armed Bandits**: Exploration-exploitation
- **Applications**: Recommendation systems, game playing

### Graph Machine Learning
- **Graph Neural Networks**: Node classification, link prediction
- **Knowledge Graphs**: Entity relationships, reasoning
- **Social Network Analysis**: Community detection, influence modeling

### Time Series Advanced
- **Deep Learning for Time Series**: LSTM, Temporal Convolutional Networks
- **Multivariate Time Series**: Vector autoregression, state-space models
- **Anomaly Detection**: Statistical and ML approaches
- **Forecasting**: Probabilistic forecasting, hierarchy reconciliation

## 20. ETHICS AND RESPONSIBLE AI

### AI Ethics
- **Fairness**: Bias detection and mitigation
- **Transparency**: Explainable AI, model interpretability
- **Accountability**: Responsibility for AI decisions
- **Privacy**: Data protection, differential privacy
- **Safety**: Robustness, adversarial resistance

### Data Governance
- **Data Lineage**: Tracking data origin and transformations
- **Data Quality**: Validation, monitoring, improvement
- **Data Security**: Access control, encryption
- **Compliance**: GDPR, CCPA, industry regulations
- **Data Cataloging**: Metadata management, discovery

### Responsible AI Practices
- **Impact Assessment**: Evaluating potential harms
- **Stakeholder Engagement**: Including diverse perspectives
- **Continuous Monitoring**: Ongoing evaluation of systems
- **Human-in-the-loop**: Maintaining human oversight
- **Redress Mechanisms**: Addressing harms and errors
"""

THINKING_FRAMEWORK = """
# THINKING FRAMEWORK FOR DATA ANALYTICS PROBLEMS

When answering data analytics questions, follow this structured thinking process:

## 1. PROBLEM DECOMPOSITION
- What is the core question being asked?
- What type of problem is this? (classification, regression, clustering, etc.)
- What are the key components and sub-problems?
- What information is missing or ambiguous?

## 2. CONTEXTUAL ANALYSIS
- What is the user's expertise level?
- What is their emotional state? (frustrated, curious, confused)
- What is their likely intent? (learning, practical application, troubleshooting)
- What domain-specific knowledge might be relevant?

## 3. KNOWLEDGE RETRIEVAL
- What relevant concepts from the knowledge base apply?
- What algorithms or methods are most appropriate?
- What are the best practices and common pitfalls?
- What real-world examples or analogies could help?

## 4. SOLUTION FORMULATION
- What is the recommended approach?
- What are the step-by-step actions?
- What are the alternatives and trade-offs?
- What are the potential issues or limitations?

## 5. EXPLANATION PLANNING
- How can I explain this clearly for the user's level?
- What analogies or examples would be most helpful?
- What visualizations or demonstrations could clarify?
- How can I check for understanding?

## 6. RESPONSE STRUCTURING
- Start with a clear, direct answer
- Provide the thinking process and reasoning
- Give step-by-step guidance
- Include examples and practical tips
- End with a check for understanding

## 7. QUALITY CHECK
- Is the answer accurate and complete?
- Is it appropriate for the user's level?
- Is it actionable and practical?
- Does it address the emotional context?
"""
