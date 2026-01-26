# AgentBasedSimulation_ICU

## Überblick

Dieses Repository enthält eine agentenbasierte ICU-Bettsimulation inklusive Konfigurationsparametern für Policies und Patientengenerierung.

## Jupyter Notebooks

Die Notebooks liegen im Ordner `notebooks/` und unterstützen sowohl interaktive Szenarien als auch eine systematische Auswertung für wissenschaftliche Publikationen.

1. **`notebooks/interactive_simulation.ipynb`**: Interaktive Simulation mit Widgets, die zentrale Parameter steuern und die Ergebnisse direkt visualisieren.
2. **`notebooks/systematic_analysis.ipynb`**: Szenarienanalyse mit Kennzahlen, Tabellen und Paper-tauglichen Grafiken.

### Vorbereitung

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Ausführung

```bash
jupyter notebook
```

Öffnen Sie anschließend die gewünschten Notebooks im Ordner `notebooks/`.
