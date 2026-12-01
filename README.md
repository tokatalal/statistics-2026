# Internet Speed vs Time of Day

Question: does internet speed (Download, Upload, Ping) change during the day?

## Files
- `main.py` - entry point (GUI by default, `--cli` for terminal)
- `project.py` - all statistics, probability and chart code
- `ui.py` - Tkinter interface (data entry, results, charts)
- `data.csv` - your measurements (created automatically when you add the first one; start from `data_template.csv`)
- `requirements.txt` - libraries to install

## Run
```
pip install -r requirements.txt
python main.py
```
Terminal only: `python main.py --cli data.csv`

## Data format
`Date, Time_Slot, Download, Upload, Ping` (Mbps, Mbps, ms).
Default slots: Dawn (3AM), Morning (8AM), Afternoon (2PM), Evening (8PM), Night (11PM).
Use the same device, place, network and test site (Speedtest / fast.com) for every measurement.
At least 3 measurements per slot are required; aim for 30 or more.

## Output (folder `results/`)
Summary statistics, probabilities, 95% confidence intervals, hypothesis tests (Shapiro, ANOVA, Kruskal-Wallis, Welch t-test, Pearson correlation) and PNG charts for the report.
