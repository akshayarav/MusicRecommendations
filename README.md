# Spotify Music Recommendation System

A neural network-based music recommendation system that learns personal listening preferences from Spotify data using PyTorch.

## Overview

This project builds a recommendation engine that:
- Extracts meaningful features from Spotify listening history and track metadata
- Trains a neural network to predict music preferences
- Generates personalized recommendations based on learned patterns

## Features

- **Data Collection**: Automated Spotify API integration to gather listening history
- **Feature Engineering**: Converts track metadata into meaningful musical characteristics
- **Neural Network**: Multi-layer architecture with dropout and batch normalization
- **Training Pipeline**: Complete ML pipeline with validation and model checkpointing

## Results

The model achieves strong performance in learning musical preferences:

### Feature Analysis
![Feature Importance](plots/top_10_most_important_features.png)

Key findings:
- Artist preferences and popularity are the strongest predictors
- Energy and danceability proxies capture musical style preferences
- Recent listening patterns significantly influence recommendations

### Training Performance
![Training Curves](plots/training_plot.png)

The model converges efficiently with stable validation performance.

### Data Insights
<p align="center">
  <img src="plots/data1.png" width="45%">
  <img src="plots/data2.png" width="45%">
</p>

Analysis reveals distinct patterns in listening behavior across different time periods and musical characteristics.

## Quick Start

1. **Setup environment:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Configure Spotify API:**
   - Create app at [Spotify Developer Dashboard](https://developer.spotify.com/dashboard)
   - Add credentials to `.env` file:
     ```
     SPOTIFY_CLIENT_ID=your_client_id
     SPOTIFY_CLIENT_SECRET=your_client_secret
     ```

3. **Collect data:**
   ```bash
   python get_tracks.py
   ```

4. **Train model:**
   ```bash
   jupyter notebook model.ipynb
   ```

## Technical Details

- **Architecture**: Multi-layer perceptron with 128→64→32 hidden units
- **Features**: 13 meaningful features derived from track metadata
- **Training**: Binary classification with negative sampling (2:1 ratio)
- **Optimization**: Adam optimizer with learning rate scheduling

## Files

- `get_tracks.py` - Spotify API data collection
- `model.ipynb` - Complete training pipeline and analysis
- `requirements.txt` - Python dependencies
- `plots/` - Generated visualizations and results

## Results Summary

The system successfully learns musical preferences from metadata alone, achieving meaningful recommendations without audio feature access. Key insights include the importance of artist affinity and the effectiveness of proxy features for musical characteristics.
