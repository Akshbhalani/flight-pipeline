# Flight Data Batch Processing Pipeline

This project implements a batch-oriented data processing system for the U.S. Department of Transportation Flight Delays dataset. The goal is to prepare data for quarterly machine learning model retraining by ingesting, transforming, and delivering large-scale flight data in a reproducible and maintainable way.

The system is built with a microservices architecture using Docker:

- **Ingestion Service (Python)**: Downloads flight data from Kaggle and loads it into PostgreSQL.  
- **Storage (PostgreSQL)**: Stores raw data, staging tables, and aggregated results.  
- **Transformation (dbt)**: Cleans and processes data into fact and summary tables, applying tests for data quality.  
- **Delivery (FastAPI)**: Provides REST API endpoints to access aggregated results and export them for downstream use.

Key features:
- Modular design with Docker Compose for reproducibility.  
- Data quality checks with dbt.  
- Secure configuration via `.env` file (Kaggle credentials and DB access).  
- Documentation of models using dbt docs.  

This pipeline ensures that raw flight records are ingested, transformed into meaningful statistics such as quarterly delays, and made available for machine learning or reporting applications.
