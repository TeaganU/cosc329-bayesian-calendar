# Bayesian Study Planner

A personalized study planning system for COSC 329 (Learning Analytics) at UBC Okanagan.

The goal of this project is to use a Bayesian network to estimate a student's understanding of different course concepts and recommend study sessions based on their current knowledge, concept difficulty, and available time.

Rather than scheduling study time equally across all topics, the system will use probabilities and expected utility to determine which study actions would be most beneficial, while considering both exam performance and stress.

## Planned Features

- Bayesian network to model a student's understanding of at least 3 concepts
- Handcrafted conditional probability tables (CPTs)
- Bayesian inference to estimate knowledge and identify areas that need improvement
- Expected utility calculations to compare different study actions
- Google Calendar integration to schedule recommended study sessions

## Technologies

- Python
- Bayesian networks
- Google Calendar API
