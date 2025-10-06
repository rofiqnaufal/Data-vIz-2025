import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

# === SETTINGS ===
EXCEL_FILE = r"D:\Work Stuff\TSG\Liga 1 Team Stats.xlsx"
TEAM1_NAME = "PSIM Yogyakarta"
TEAM2_NAME = "PSM"
TEAM1_COLOR = "#2541be"
TEAM2_COLOR = "#c1062e"


# === HELPER FUNCTIONS ===
def load_and_preprocess_data(file_path):
    """Load and preprocess data from Excel file"""
    xl = pd.ExcelFile(file_path)

    print(f"Number of sheets in file: {len(xl.sheet_names)}")
    print("Sheets:", xl.sheet_names)

    if len(xl.sheet_names) != 18:
        print("⚠️ Warning: Expected 18 sheets, but found", len(xl.sheet_names))

    all_data = []
    for sheet in xl.sheet_names:
        df = xl.parse(sheet)
        df["Sheet_name"] = sheet
        all_data.append(df)

    return pd.concat(all_data, ignore_index=True)


def extract_opponent(row_team, row_match):
    """Extract opponent from match string"""
    parts = str(row_match).rsplit(' ', 1)
    sides_part = parts[0] if len(parts) > 1 else str(row_match)
    sides = [s.strip() for s in sides_part.split('-')]

    if len(sides) == 2:
        home, away = sides
        if row_team == home:
            return away
        if row_team == away:
            return home
    return None


def calculate_team_averages(all_data):
    """Calculate team averages"""
    return all_data.groupby("Team").mean(numeric_only=True).reset_index()


def calculate_opponent_metrics(all_data):
    """Calculate opponent-based metrics"""
    opponent_avg_data = []

    for index, row in all_data.iterrows():
        team = row["Team"]
        opponent = row["Opponent"]

        opponent_match_data = all_data[
            (all_data["Team"] == opponent) &
            (all_data["Match"].str.contains(team, na=False))
            ]

        if not opponent_match_data.empty:
            opponent_stats = opponent_match_data.iloc[0].copy()
            opponent_stats["Team"] = team
            opponent_avg_data.append(opponent_stats)

    opponent_avg_df = pd.DataFrame(opponent_avg_data)

    if not opponent_avg_df.empty:
        numeric_columns = opponent_avg_df.select_dtypes(include=[np.number]).columns
        opponent_avg_df[numeric_columns] = opponent_avg_df[numeric_columns].apply(pd.to_numeric, errors='coerce')
    else:
        print("Warning: No opponent data found.")

    return opponent_avg_df.groupby("Team") if not opponent_avg_df.empty else None


def create_pizza_plot(percentiles_df, metrics, rename_labels, bg_colors, title, team1_name, team2_name, team1_color,
                      team2_color):
    """Create a pizza plot with the given metrics and data"""
    N = len(metrics)
    angles = np.linspace(0, 2 * np.pi, N, endpoint=False).tolist()

    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))
    width = 2 * np.pi / N / 3

    # Background wedges
    for i, angle in enumerate(angles):
        ax.bar(angle, 100, width=2 * np.pi / N, color=bg_colors[i % len(bg_colors)], alpha=1, zorder=0, align="center")

    # Divider lines
    for angle in angles:
        ax.plot([angle, angle], [0, 100], color="black", lw=1.2, zorder=1)

    # Team bars
    team1_row = percentiles_df.loc[[s for s in percentiles_df.index if team1_name.lower() in s.lower()][0]]
    team2_row = percentiles_df.loc[[s for s in percentiles_df.index if team2_name.lower() in s.lower()][0]]

    for i, metric in enumerate(metrics):
        angle = angles[i]

        # Team 1 bar
        ax.bar(angle - width / 2, team1_row[metric], width=width, color=team1_color, alpha=0.85)
        ax.text(
            angle - width / 2, team1_row[metric] + 3, f"{int(team1_row[metric])}",
            ha='center', va='center', fontsize=9, color="white", weight='bold',
            bbox=dict(boxstyle="round,pad=0.2", facecolor=team1_color, edgecolor="black", linewidth=0.8)
        )

        # Team 2 bar
        ax.bar(angle + width / 2, team2_row[metric], width=width, color=team2_color, alpha=0.85)
        ax.text(
            angle + width / 2, team2_row[metric] + 3, f"{int(team2_row[metric])}",
            ha='center', va='center', fontsize=9, color="white", weight='bold',
            bbox=dict(boxstyle="round,pad=0.2", facecolor=team2_color, edgecolor="black", linewidth=0.8)
        )

    # Labels
    labels = [rename_labels[m] for m in metrics]
    ax.set_xticks(angles)
    ax.set_xticklabels([])

    for angle, label in zip(angles, labels):
        angle_deg = np.degrees(angle)
        rotation = angle_deg + 90
        if rotation > 90 and rotation < 270:
            rotation += 180

        ax.text(
            angle, ax.get_rmax() * 1.08, label,
            ha='center', va='center', rotation=rotation, rotation_mode='anchor',
            fontsize=9, weight='bold'
        )

    ax.set_yticks([20, 40, 60, 80, 100])
    ax.set_yticklabels([])

    # Title
    fig.suptitle(title, size=12, weight='bold', y=0.98)

    # Legend
    legend_elements = [
        Patch(facecolor=team1_color, label=team1_name),
        Patch(facecolor=team2_color, label=team2_name)
    ]
    ax.legend(handles=legend_elements, loc='upper right', bbox_to_anchor=(1.2, 1.0))

    plt.tight_layout()
    plt.show()


# === MAIN CODE ===
# Load and preprocess data
all_data = load_and_preprocess_data(EXCEL_FILE)

# Data cleaning
numeric_columns = all_data.select_dtypes(include=[np.number]).columns
all_data[numeric_columns] = all_data[numeric_columns].apply(pd.to_numeric, errors='coerce')
all_data['Match'] = all_data['Match'].astype(str).str.strip()

# Add opponent column
all_data['Opponent'] = all_data.apply(lambda x: extract_opponent(x['Team'], x['Match']), axis=1)

# Calculate averages and metrics
team_avg_df = calculate_team_averages(all_data)
grouped_opponent_data = calculate_opponent_metrics(all_data)

# === CHANCE CREATION PLOT ===
chance_metrics = {
    "Crosses": ["Crosses"],
    "Set-pieces with shots": ["Set-pieces with shots"],
    "Shots from outside penalty area": ["Shots from outside penalty area"],
    "Deep + Final third passes": ["Deep completed passes", "Passes to final third"],
    "Penalty area entries via runs": ["Penalty area entries via runs"],
    "Total positional attacks": ["Total positional attacks"],
    "Total counter-attacks": ["Total counterattacks"]
}

chance_metrics_data = {}
for team in team_avg_df["Team"].unique():
    team_data = team_avg_df[team_avg_df["Team"] == team].iloc[0]
    team_metrics = {}

    for metric_name, metric_cols in chance_metrics.items():
        if metric_name == "Deep + Final third passes":
            total = sum(team_data[col] for col in metric_cols if col in team_data)
            team_metrics[metric_name] = total
        else:
            for col in metric_cols:
                if col in team_data:
                    team_metrics[metric_name] = team_data[col]
                    break

    chance_metrics_data[team] = team_metrics

chance_metric_df = pd.DataFrame(chance_metrics_data).T
chance_percentiles = chance_metric_df.rank(pct=True) * 100

chance_rename_labels = {
    "Shots from outside penalty area": "Long-range\nshots",
    "Deep + Final third passes": "Penetrative\npasses",
    "Penalty area entries via runs": "Penetrative\nruns",
    "Set-pieces with shots": "Set-piece\nthreat",
    "Crosses": "Crosses",
    "Total counter-attacks": "Counter-\nattacks",
    "Total positional attacks": "Positional\nattacks"
}

chance_bg_colors = [
    "#f0f0f0", "#e6f2ff", "#fff0f0", "#f9f0ff",
    "#f0fff0", "#ffffe6", "#f0f5ff"
]

create_pizza_plot(
    chance_percentiles, list(chance_metrics.keys()), chance_rename_labels, chance_bg_colors,
    f"Chance Creation Comparison – Liga 1 (2025)\nPercentile Rank vs Liga 1 Teams | {TEAM1_NAME} & {TEAM2_NAME}",
    TEAM1_NAME, TEAM2_NAME, TEAM1_COLOR, TEAM2_COLOR
)

# === DEFENSIVE STYLE PLOT ===
defensive_metrics_data = {}
for team in team_avg_df["Team"].unique():
    main_team_stats = team_avg_df[team_avg_df["Team"] == team].iloc[0]

    if grouped_opponent_data and team in grouped_opponent_data.groups:
        team_opponent_stats = grouped_opponent_data.get_group(team).mean(numeric_only=True)
    else:
        team_opponent_stats = pd.Series(0, index=all_data.columns)

    defensive_metrics = {}

    # Pressing Intensity (PPDA - lower is better)
    defensive_metrics["Pressing Intensity"] = main_team_stats.get("PPDA", 0)

    # Offside Trap
    denominator = team_opponent_stats.get("Deep completed passes", 1)
    defensive_metrics["Offside Trap"] = team_opponent_stats.get("Offsides", 0) / denominator if denominator > 0 else 0

    # Aggressiveness
    numerator = (
            main_team_stats.get("Interceptions", 0) +
            main_team_stats.get("Total sliding tackles", 0) +
            main_team_stats.get("Total defensive duels", 0)
    )
    denominator = team_opponent_stats.get("Total passes", 1)
    aggressiveness_value = numerator / denominator if denominator > 0 else 0
    defensive_metrics["Aggressiveness"] = aggressiveness_value
    # Discipline
    if main_team_stats.get("Fouls", 0) > 0:
        defensive_metrics["Discipline"] = aggressiveness_value / main_team_stats.get("Fouls")
    else:
        # If a team has committed no fouls, assign a very high discipline score.
        # You could set this to the maximum value found later, or simply a high number like 100.
        defensive_metrics["Discipline"] = 100

    # Aerial Dominance
    denominator = main_team_stats.get("Total aerial duels", 1)
    defensive_metrics["Aerial Dominance"] = main_team_stats.get("Successful aerial duels",
                                                                0) / denominator if denominator > 0 else 0

    defensive_metrics_data[team] = defensive_metrics

defensive_metric_df = pd.DataFrame(defensive_metrics_data).T
defensive_metric_df["Pressing Intensity"] = 100 - defensive_metric_df["Pressing Intensity"].rank(pct=True) * 100

for col in defensive_metric_df.columns:
    if col != "Pressing Intensity":
        defensive_metric_df[col] = defensive_metric_df[col].rank(pct=True) * 100

defensive_percentiles = defensive_metric_df

defensive_rename_labels = {
    "Pressing Intensity": "Pressing\nIntensity",
    "Offside Trap": "Offside\nTrap",
    "Aggressiveness": "Aggressiveness",
    "Discipline": "Discipline",
    "Aerial Dominance": "Aerial\nDominance"
}

defensive_bg_colors = [
    "#f0f0f0", "#e6f2ff", "#fff0f0", "#f9f0ff", "#f0fff0"
]

create_pizza_plot(
    defensive_percentiles, list(defensive_rename_labels.keys()), defensive_rename_labels, defensive_bg_colors,
    f"Defensive Style Comparison – Liga 1 (2025)\nPercentile Rank vs Liga 1 Teams | {TEAM1_NAME} & {TEAM2_NAME}",
    TEAM1_NAME, TEAM2_NAME, TEAM1_COLOR, TEAM2_COLOR
)