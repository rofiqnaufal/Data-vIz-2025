import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

# === SETTINGS ===
file_path = r"D:\Work Stuff\TSG\Liga 1 Team Stats.xlsx"
# Default teams to highlight (can be changed by user)
team1_name = "PSIM Yogyakarta"
team2_name = "PSM"
team1_color = "#2541be"
team2_color = "#c1062e"
other_color = "gray"


# === HELPER FUNCTIONS ===
def set_highlight_teams(team1, team2, color1="#2541be", color2="#c1062e"):
    """Set which two teams to highlight and their colors"""
    global team1_name, team2_name, team1_color, team2_color
    team1_name = team1
    team2_name = team2
    team1_color = color1
    team2_color = color2
    print(f"Highlighting teams: {team1_name} ({team1_color}) and {team2_name} ({team2_color})")


def load_and_preprocess_data(file_path):
    """Load and preprocess the data from Excel file"""
    xl = pd.ExcelFile(file_path)

    print(f"Number of sheets in file: {len(xl.sheet_names)}")
    print("Sheets:", xl.sheet_names)

    if len(xl.sheet_names) != 18:
        print("⚠️ Warning: Expected 18 sheets, but found", len(xl.sheet_names))

    # Read all data
    all_data = []
    for sheet in xl.sheet_names:
        df = xl.parse(sheet)
        df["Sheet_name"] = sheet
        all_data.append(df)

    all_data = pd.concat(all_data, ignore_index=True)

    # Data cleaning
    numeric_columns = all_data.select_dtypes(include=[np.number]).columns
    all_data[numeric_columns] = all_data[numeric_columns].apply(pd.to_numeric, errors='coerce')
    all_data['Match'] = all_data['Match'].astype(str).str.strip()

    return all_data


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
    """Calculate team averages and derived metrics"""
    team_avg_df = all_data.groupby("Team").mean(numeric_only=True).reset_index()

    # Add derived metrics
    team_avg_df["Shot_outside_ratio"] = team_avg_df["Shots from outside penalty area"] / team_avg_df["Total shots"]
    team_avg_df["Crossing_ratio"] = team_avg_df["Crosses"] / team_avg_df["Total passes"]
    team_avg_df["Pass_distance_ratio"] = team_avg_df["Average pass length"]
    team_avg_df["Setpiece_threat_ratio"] = team_avg_df["Set-pieces with shots"] / team_avg_df["Total set-pieces"]
    team_avg_df["Aerial_dominance_ratio"] = team_avg_df["% of aerial duels won"] / 100
    team_avg_df["Pressing_Intensity"] = team_avg_df["Ball recoveries medium"] + team_avg_df["Ball recoveries high"]

    return team_avg_df


def calculate_opponent_metrics(all_data, team_avg_df):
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
        numeric_columns_opponent = opponent_avg_df.select_dtypes(include=[np.number]).columns
        opponent_avg_df[numeric_columns_opponent] = opponent_avg_df[numeric_columns_opponent].apply(
            pd.to_numeric, errors='coerce')
    else:
        print("Warning: No opponent data found.")

    return opponent_avg_df


def add_opponent_based_metrics(plot_df, team_avg_df, opponent_avg_df):
    """Add opponent-based metrics to plot dataframe"""
    plot_df["Offside_trap_ratio"] = np.nan
    plot_df["Aggressiveness_ratio"] = np.nan

    if not opponent_avg_df.empty:
        grouped_opponent_data = opponent_avg_df.groupby("Team")

        for team_name in plot_df["Team"]:
            if team_name in grouped_opponent_data.groups:
                main_team_avg_stats = team_avg_df[team_avg_df["Team"] == team_name].iloc[0]
                team_opponent_avg_stats = grouped_opponent_data.get_group(team_name).mean(numeric_only=True)

                # Offside trap ratio
                denominator_deep_passes = team_opponent_avg_stats.get("Deep completed passes", 1)
                offside_trap_ratio = team_opponent_avg_stats.get("Offsides",
                                                                 0) / denominator_deep_passes if denominator_deep_passes > 0 else 0

                # Aggressiveness ratio
                aggressiveness_numerator = (
                        main_team_avg_stats.get("Interceptions", 0) +
                        main_team_avg_stats.get("Total sliding tackles", 0) +
                        main_team_avg_stats.get("Total defensive duels", 0)
                )
                denominator_total_passes = team_opponent_avg_stats.get("Total passes", 1)
                aggressiveness_ratio = aggressiveness_numerator / denominator_total_passes if denominator_total_passes > 0 else 0

                plot_df.loc[plot_df["Team"] == team_name, "Offside_trap_ratio"] = offside_trap_ratio
                plot_df.loc[plot_df["Team"] == team_name, "Aggressiveness_ratio"] = aggressiveness_ratio

    return plot_df


def get_team_annotation(team_name, plot_df, metric_info):
    """Generate annotation text for a team based on metric info"""
    team_data = plot_df[plot_df["Team"] == team_name]
    if team_data.empty:
        return f"{team_name}\nNo data"

    annotation_parts = [team_name]
    for metric, format_str in metric_info.items():
        if metric in team_data.columns:
            value = team_data[metric].values[0]
            annotation_parts.append(format_str.format(value))

    return "\n".join(annotation_parts)


def create_beeswarm_plot(data, x_var, title, x_label_left, x_label_right,
                         team1_annotation, team2_annotation, cmap="RdYlGn",
                         league_avg_y_pos=0.7, league_avg_x_offset=0, reverse_gradient=False):
    """Create a standardized beeswarm plot with flexible team highlighting"""
    plt.figure(figsize=(10, 6))
    sns.swarmplot(x=x_var, data=data, color=other_color, size=7, alpha=0.7)

    ax = plt.gca()
    x_min, x_max = ax.get_xlim()
    y_min, y_max = ax.get_ylim()

    # Background gradient - handle reverse logic
    gradient = np.linspace(0, 1, 256).reshape(1, -1)
    if reverse_gradient:
        gradient = np.flip(gradient)
    ax.imshow(gradient, extent=[x_min, x_max, y_min, y_max],
              aspect='auto', cmap=cmap, alpha=0.35, zorder=0)

    # League average line
    mean_val = data[x_var].mean()
    plt.axvline(mean_val, color="black", linestyle="--", linewidth=1, alpha=0.7)
    plt.text(mean_val + league_avg_x_offset, league_avg_y_pos, "League Avg", rotation=90,
             ha="center", va="bottom", fontsize=9, color="black")

    # Highlight Team 1
    team1_data = data[data["Team"] == team1_name]
    if not team1_data.empty:
        plt.scatter(team1_data[x_var], [0], color=team1_color, s=120, edgecolor="black", zorder=3)
        plt.annotate(team1_annotation, (team1_data[x_var].values[0], 0),
                     xytext=(0, 10), textcoords="offset points",
                     ha="center", color=team1_color, fontsize=9, weight="bold")

    # Highlight Team 2
    team2_data = data[data["Team"] == team2_name]
    if not team2_data.empty:
        plt.scatter(team2_data[x_var], [0], color=team2_color, s=120, edgecolor="black", zorder=3)
        plt.annotate(team2_annotation, (team2_data[x_var].values[0], 0),
                     xytext=(0, -30), textcoords="offset points",
                     ha="center", color=team2_color, fontsize=9, weight="bold")

    # Labels and formatting
    plt.xlabel("")
    plt.xticks([])
    plt.yticks([])
    plt.title(title, fontsize=14, weight="bold")

    ax.text(0, -0.01, x_label_left, ha="left", va="top",
            fontsize=14, color="Black", transform=ax.transAxes)
    ax.text(1, -0.01, x_label_right, ha="right", va="top",
            fontsize=14, color="Black", transform=ax.transAxes)

    plt.margins(x=0.05, y=0.3)
    plt.subplots_adjust(bottom=0.25)
    plt.show()


def create_scatter_plot(data, x_var, y_var, title, x_label, y_label,
                        quadrant_labels, invert_y=False):
    """Create a standardized scatter plot with quadrant analysis"""
    plt.figure(figsize=(10, 8))
    ax = plt.gca()

    # Calculate data limits
    x_min, x_max = data[x_var].min(), data[x_var].max()
    y_min, y_max = data[y_var].min(), data[y_var].max()

    x_buffer = (x_max - x_min) * 0.1
    y_buffer = (y_max - y_min) * 0.1

    ax.set_xlim(x_min - x_buffer, x_max + x_buffer)
    ax.set_ylim(y_min - y_buffer, y_max + y_buffer)

    # Midpoints for quadrants
    x_mid = (x_min + x_max) / 2
    y_mid = (y_min + y_max) / 2

    # Create background gradient
    xx, yy = np.meshgrid(
        np.linspace(x_min - x_buffer, x_max + x_buffer, 200),
        np.linspace(y_min - y_buffer, y_max + y_buffer, 200)
    )

    colors = [(1, 0, 0), (1, 1, 0), (0, 1, 0)]
    cm = LinearSegmentedColormap.from_list("red_yellow_green", colors, N=200)

    # Gradient calculation
    if title == "Pressing Intensity":
        x_range_total = (x_max + x_buffer) - (x_min - x_buffer)
        y_range_total = (y_max + y_buffer) - (y_min - y_buffer)
        x_range_total = max(x_range_total, 1)
        y_range_total = max(y_range_total, 1)

        norm_xx = (xx - (x_min - x_buffer)) / x_range_total
        norm_yy = 1 - (yy - (y_min - y_buffer)) / y_range_total
        gradient = (norm_xx + norm_yy) / 2

    elif title == "Discipline: Fouls vs Defensive Aggressiveness":
        x_range_total = (x_max + x_buffer) - (x_min - x_buffer)
        y_range_total = (y_max + y_buffer) - (y_min - y_buffer)
        x_range_total = max(x_range_total, 1)
        y_range_total = max(y_range_total, 1)

        norm_xx = 1 - (xx - (x_min - x_buffer)) / x_range_total
        norm_yy = (yy - (y_min - y_buffer)) / y_range_total
        gradient = (norm_xx + norm_yy) / 2

    elif title == "Defensive Efficiency: Shots Against vs xGA":
        x_range_total = (x_max + x_buffer) - (x_min - x_buffer)
        y_range_total = (y_max + y_buffer) - (y_min - y_buffer)
        x_range_total = max(x_range_total, 1)
        y_range_total = max(y_range_total, 1)

        norm_xx = (xx - (x_min - x_buffer)) / x_range_total
        norm_yy = (yy - (y_min - y_buffer)) / y_range_total
        gradient = 1 - (norm_xx + norm_yy) / 2

    else:
        x_range = max(x_max - x_min, 1)
        y_range = max(y_max - y_min, 1)
        gradient = ((xx - (x_min - x_buffer)) / (x_range + 2 * x_buffer) +
                    (yy - (y_min - y_buffer)) / (y_range + 2 * y_buffer))
        gradient = gradient / gradient.max()

    gradient = np.clip(gradient, 0, 1)
    ax.imshow(gradient, extent=[x_min - x_buffer, x_max + x_buffer,
                                y_min - y_buffer, y_max + y_buffer],
              origin='lower', cmap=cm, alpha=0.35, aspect='auto')

    # Scatter plot
    plt.scatter(data[x_var], data[y_var], color=other_color, alpha=0.7, s=100)

    # Highlight Team 1
    team1_data = data[data["Team"] == team1_name]
    if not team1_data.empty:
        plt.scatter(team1_data[x_var], team1_data[y_var], color=team1_color,
                    s=200, edgecolor="black", zorder=3)
        plt.annotate(team1_name, (team1_data[x_var].values[0], team1_data[y_var].values[0]),
                     xytext=(5, 5), textcoords="offset points",
                     ha="left", color=team1_color, fontsize=10, weight="bold")

    # Highlight Team 2
    team2_data = data[data["Team"] == team2_name]
    if not team2_data.empty:
        plt.scatter(team2_data[x_var], team2_data[y_var], color=team2_color,
                    s=200, edgecolor="black", zorder=3)
        plt.annotate(team2_name, (team2_data[x_var].values[0], team2_data[y_var].values[0]),
                     xytext=(5, 5), textcoords="offset points",
                     ha="left", color=team2_color, fontsize=10, weight="bold")

    # Add quadrant lines
    plt.axvline(x=x_mid, color='black', linestyle='--', alpha=0.7)
    plt.axhline(y=y_mid, color='black', linestyle='--', alpha=0.7)

    # Add quadrant annotations - MODIFIED: no box, gray, semi-transparent
    quadrant_positions = [
        ((x_min + x_mid) / 2, (y_min + y_mid) / 2),
        ((x_mid + x_max) / 2, (y_min + y_mid) / 2),
        ((x_min + x_mid) / 2, (y_mid + y_max) / 2),
        ((x_mid + x_max) / 2, (y_mid + y_max) / 2)
    ]

    for (x_pos, y_pos), label in zip(quadrant_positions, quadrant_labels):
        plt.text(x_pos, y_pos, label, ha="center", va="center", fontsize=10,
                 color='#404040', alpha=0.8)

    # Special handling
    if title == "Goal Conversion Efficiency: Goals vs xG":
        plt.plot([x_min - x_buffer, x_max + x_buffer],
                 [y_min - y_buffer, y_max + y_buffer],
                 'k--', alpha=0.7, linewidth=2)

    if invert_y:
        plt.gca().invert_yaxis()

    plt.xlabel(x_label, fontsize=12)
    plt.ylabel(y_label, fontsize=12)
    plt.title(title, fontsize=14, weight="bold")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()


# === MAIN EXECUTION ===
def main():
    # Set which teams to highlight (can be customized)
    # set_highlight_teams("Persib", "Persija", "#0000FF", "#FF0000")  # Example: change teams

    # Load and preprocess data
    all_data = load_and_preprocess_data(file_path)
    all_data["Opponent"] = all_data.apply(
        lambda r: extract_opponent(r["Team"], r["Match"]), axis=1)

    # Calculate metrics
    team_avg_df = calculate_team_averages(all_data)
    plot_df = team_avg_df.copy()
    opponent_avg_df = calculate_opponent_metrics(all_data, team_avg_df)
    plot_df = add_opponent_based_metrics(plot_df, team_avg_df, opponent_avg_df)

    # Prepare data for the new scatter plot
    defense_df = team_avg_df[["Team", "Total shots against"]].copy()

    # Get opponent xG data
    opponent_xg_data = []
    for team_name in defense_df["Team"]:
        team_opponent_data = opponent_avg_df[opponent_avg_df["Team"] == team_name]
        if not team_opponent_data.empty:
            xg_value = team_opponent_data["xG"].mean()
            opponent_xg_data.append(xg_value)
        else:
            opponent_xg_data.append(np.nan)

    defense_df["xGA"] = opponent_xg_data
    defense_df = defense_df.dropna()

    # Generate annotations for highlighted teams
    team1_annotations = {
        "Shot_outside_ratio": "Avg shot dist: {:.1f}m",
        "Crossing_ratio": "Avg crosses p90: {:.1f}",
        "Pass_distance_ratio": "Avg pass dist: {:.1f}m",
        "Setpiece_threat_ratio": "Dangerous set-pieces p90: {:.1f}",
        "Aerial_dominance_ratio": "Succ. aer. duels: {:.1f}%",
        "Offside_trap_ratio": "Offside trap ratio: {:.1f}",
        "Aggressiveness_ratio": "Aggressiveness ratio: {:.1f}"
    }

    team2_annotations = team1_annotations.copy()

    # Beeswarm plots configuration
    beeswarm_configs = [
        ("Shot_outside_ratio", "Shot Selection: Inside vs Outside Penalty Area",
         "More shots inside box", "More shots outside box",
         get_team_annotation(team1_name, plot_df, {"Average shot distance": "Avg shot dist: {:.1f}m"}),
         get_team_annotation(team2_name, plot_df, {"Average shot distance": "Avg shot dist: {:.1f}m"}),
         "RdYlGn_r"),

        ("Crossing_ratio", "Crossing Frequency",
         "Less crosses", "More crosses",
         get_team_annotation(team1_name, plot_df, {"Crosses": "Avg crosses p90: {:.1f}"}),
         get_team_annotation(team2_name, plot_df, {"Crosses": "Avg crosses p90: {:.1f}"})),

        ("Pass_distance_ratio", "Pass Distance",
         "Short passes", "Long passes",
         get_team_annotation(team1_name, plot_df, {"Average pass length": "Avg pass dist: {:.1f}m"}),
         get_team_annotation(team2_name, plot_df, {"Average pass length": "Avg pass dist: {:.1f}m"}),
         "RdYlGn", 0.7, 0, True),

        ("Setpiece_threat_ratio", "Set-piece Threat",
         "Less threat from set-pieces", "More threat from set-pieces",
         get_team_annotation(team1_name, plot_df, {"Set-pieces with shots": "Dangerous set-pieces p90: {:.1f}"}),
         get_team_annotation(team2_name, plot_df, {"Set-pieces with shots": "Dangerous set-pieces p90: {:.1f}"})),

        ("Aerial_dominance_ratio", "Aerial Dominance",
         "Weaker in the air", "Dominant in the air",
         get_team_annotation(team1_name, plot_df, {"% of aerial duels won": "Succ. aer. duels: {:.1f}%"}),
         get_team_annotation(team2_name, plot_df, {"% of aerial duels won": "Succ. aer. duels: {:.1f}%"})),

        ("Offside_trap_ratio", "Offside Trap Effectiveness",
         "Less effective offside trap", "More effective offside trap",
         get_team_annotation(team1_name, plot_df, {"Offside_trap_ratio": "Offside trap ratio: {:.1f}"}),
         get_team_annotation(team2_name, plot_df, {"Offside_trap_ratio": "Offside trap ratio: {:.1f}"}),
         "RdYlGn_r", 0.5, 0.02, True),

        ("Aggressiveness_ratio", "Defensive Aggressiveness",
         "Less aggressive defense", "More aggressive defense",
         get_team_annotation(team1_name, plot_df, {"Aggressiveness_ratio": "Aggressiveness ratio: {:.1f}"}),
         get_team_annotation(team2_name, plot_df, {"Aggressiveness_ratio": "Aggressiveness ratio: {:.1f}"}),
         "RdYlGn_r", 0.7, 0, True),
    ]

    # Create beeswarm plots
    for config in beeswarm_configs:
        if len(config) == 9:
            create_beeswarm_plot(plot_df, *config[:6], league_avg_y_pos=config[7],
                                 league_avg_x_offset=config[8], reverse_gradient=config[9])
        elif len(config) == 8:
            create_beeswarm_plot(plot_df, *config[:6], league_avg_y_pos=config[7],
                                 league_avg_x_offset=config[8])
        elif len(config) == 7:
            create_beeswarm_plot(plot_df, *config[:6], cmap=config[6])
        else:
            create_beeswarm_plot(plot_df, *config)

    # Scatter plots
    scatter_configs = [
        ("Total shots", "Average passes per possession", "Directness",
         "Total Shots", "Average Passes per Possession",
         ["Direct,\nbut ineffective\nmaybe defensive", "Direct,\ncounter-attacking,\nefficient",
          "Possession-based,\nbut ineffective", "Dominant,\naggressive"]),

        ("Pressing_Intensity", "PPDA", "Pressing Intensity",
         "Ball Recoveries in Middle and Final Third", "PPDA (Passes per Defensive Action)",
         ["", "High intensity,\neffective",
          "Low block,\nlow Intensity", "Low intensity,\nbut effective"], True),

        ("xG", "Goals", "Goal Conversion Efficiency: Goals vs xG",
         "Expected Goals (xG)", "Actual Goals",
         ["Low xG\nLow Goals", "High xG\nLow Goals\n(Poor Finishing)",
          "Low xG\nHigh Goals\n(Clinical)", "High xG\nHigh Goals\n(Effective)"]),

        ("Fouls", "Aggressiveness_ratio", "Discipline: Fouls vs Defensive Aggressiveness",
         "Fouls", "Defensive Aggressiveness",
         ["Low Fouls\nLow Aggressiveness\n(Passive)", "High Fouls\nLow Aggressiveness\n(Reckless)",
          "Low Fouls\nHigh Aggressiveness\n(Disciplined)", "High Fouls\nHigh Aggressiveness\n(Aggressive)"]),

        ("Total shots against", "xGA", "Defensive Efficiency: Shots Against vs xGA",
         "Total Shots Against", "xGA (Opponent's xG)",
         ["Few Shots\nLow xGA\n(Strong Defense)", "Many Shots\nLow xGA\n(Lucky Defense)",
          "Few Shots\nHigh xGA\n(Unlucky Defense)", "Many Shots\nHigh xGA\n(Weak Defense)"])
    ]

    for config in scatter_configs[:-1]:
        create_scatter_plot(plot_df, *config)

    # Create the new scatter plot with the prepared data
    create_scatter_plot(defense_df, "Total shots against", "xGA",
                        "Defensive Efficiency: Shots Against vs xGA",
                        "Total Shots Against", "xGA (Opponent's xG)",
                        ["Few Shots Allowed\nLow xGA", "Many Shots Allowed\nLow xGA",
                         "Few Shots Allowed\nHigh xGA", "Many Shots Allowed\nHigh xGA"])


if __name__ == "__main__":
    main()