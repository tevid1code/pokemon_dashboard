from dash import Dash, callback, Output, Input, State, dcc, html
from dash.dependencies import ALL
import dash_bootstrap_components as dbc
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# Load your CSV
csv_path = "pokemon1.csv"
import pandas as pd

try:
    df = pd.read_csv(csv_path, encoding="utf-8")
except UnicodeDecodeError:
    try:
        df = pd.read_csv(csv_path, encoding="utf-16", sep="\t")
    except Exception:
        df = pd.read_csv(csv_path, encoding="latin1")

# --- Normalize and rename important columns ---
rename_map = {
    "national_number": "#",
    "english_name": "Name",
    "primary_type": "Type 1",
    "secondary_type": "Type 2",
}

df = df.rename(columns=rename_map)

# Compute "Total" column
stats = ["hp", "attack", "defense", "sp_attack", "sp_defense", "speed"]
df["Total"] = df[stats].sum(axis=1)

# Clean missing Type 2 entries
df["Type 2"] = df["Type 2"].fillna("None")

# Ensure Pokémon numbers are integers
df["#"] = pd.to_numeric(df["#"], errors="coerce").astype("Int64")

# --- Sprite URL helper ---
def get_sprite_url(pokedex_number):
    try:
        return f"https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/{int(pokedex_number)}.png"
    except:
        return ""

# --- Double Donut Chart for Type Distribution ---
type1_counts = df["Type 1"].value_counts().reset_index()
type1_counts.columns = ["Type", "Count"]

type2_counts = df["Type 2"][df["Type 2"].str.lower() != "none"].value_counts().reset_index()
type2_counts.columns = ["Type", "Count"]

color_map = {
    "Grass": "#4CAF50", "Fire": "#F44336", "Water": "#2196F3", "Bug": "#8BC34A",
    "Normal": "#BDBDBD", "Poison": "#9C27B0", "Electric": "#FFEB3B", "Ground": "#A1887F",
    "Fairy": "#F8BBD0", "Fighting": "#E57373", "Psychic": "#F06292", "Rock": "#795548",
    "Ghost": "#7E57C2", "Ice": "#81D4FA", "Dragon": "#1976D2", "Dark": "#616161",
    "Steel": "#90A4AE", "Flying": "#64B5F6"
}

inner_colors = [color_map.get(t.title(), "#CCCCCC") for t in type1_counts["Type"]]
outer_colors = [color_map.get(t.title(), "#CCCCCC") for t in type2_counts["Type"]]

# Combine primary and secondary type counts into a single distribution for the pie
combined_types = pd.concat([
    df["Type 1"].dropna().astype(str),
    df["Type 2"][df["Type 2"].str.lower() != "none"].dropna().astype(str)
])
combined_counts = combined_types.value_counts().reset_index()
combined_counts.columns = ["Type", "Count"]

donut_fig = go.Figure()
donut_fig.add_trace(go.Pie(
    labels=combined_counts["Type"],
    values=combined_counts["Count"],
    hole=0.5,
    marker=dict(colors=[color_map.get(t.title(), "#CCCCCC") for t in combined_counts["Type"]], line=dict(color="white", width=2)),
    hoverinfo="label+percent+value",
    textinfo='label+value+percent',
    textposition='inside',
    insidetextorientation='radial',
    textfont=dict(size=12),
    showlegend=True
))
donut_fig.update_layout(
    title_text="Pokemon Types — Combined Primary & Secondary",
    margin=dict(t=60, b=20, l=20, r=20),
    height=520,
    legend=dict(orientation="h", yanchor="bottom", y=-0.12, xanchor="center", x=0.5)
)

# --- Additional type-summary chart: average Total by Type 1 ---
try:
    avg_total_by_type = df.groupby("Type 1")["Total"].mean().sort_values(ascending=False).reset_index()
    # color list aligned to type names
    bar_colors = [color_map.get(t.title(), "#CCCCCC") for t in avg_total_by_type["Type 1"]]
    type_summary_fig = px.bar(avg_total_by_type, x="Type 1", y="Total", title="Average Total by Primary Type",
                              color=avg_total_by_type["Type 1"], color_discrete_map={t: color_map.get(t.title(), "#CCCCCC") for t in avg_total_by_type["Type 1"]}, template="plotly_white")
    type_summary_fig.update_layout(xaxis_title="Primary Type", yaxis_title="Average Total", showlegend=False)
except Exception:
    type_summary_fig = go.Figure()
    type_summary_fig.update_layout(title_text="Average Total by Primary Type")


    @callback(
        Output("type-summary", "figure"),
        Input("double-type-donut", "clickData")
    )
    def donut_click_update(clickData):
        # If no click, return the overall average Total by Type chart
        if not clickData:
            return type_summary_fig
        try:
            pts = clickData.get("points", [])
            if not pts:
                return type_summary_fig
            pt = pts[0]
            # Try to extract the type label from possible keys
            label = pt.get("label") or pt.get("pointLabel") or pt.get("hovertext") or pt.get("x")
            if not label:
                return type_summary_fig

            # subset rows where Type 1 or Type 2 matches the clicked label
            df_sub = df[(df["Type 1"] == label) | (df["Type 2"] == label)]
            if df_sub.empty:
                fig = go.Figure()
                fig.update_layout(title_text=f"No Pokémon found for type {label}")
                return fig

            # compute average for each stat
            stat_list = stats + ["Total"]
            mean_vals = [float(df_sub[s].mean()) if s in df_sub.columns else 0 for s in stat_list]
            df_stats = pd.DataFrame({"stat": [s.title() for s in stat_list], "value": mean_vals})

            fig = px.bar(df_stats, x="value", y="stat", orientation="h", title=f"Average stats for type: {label} (n={len(df_sub)})", template="plotly_white", color="stat")
            fig.update_layout(yaxis=dict(autorange="reversed"), showlegend=False, xaxis_title="Average value")
            return fig
        except Exception:
            return type_summary_fig

# --- Dash App ---
app = Dash(__name__, external_stylesheets=[dbc.themes.SANDSTONE])

app.layout = dbc.Container([
    dbc.NavbarSimple(brand="Pokédex Dashboard", color="primary", dark=True, fluid=True, className="mb-4"),
    # Top-level Tabs. Tab 1 will include a compact filter card; Chart tab has its own filters.

    dbc.Tabs([
        dbc.Tab(label="📋 Table", tab_id="table", children=[
            # Minimal controls: ordering by Ndex or Total and Top-N; user requested "just table" so keep controls tiny
            dbc.Card([
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            dbc.Label("Order/Filter"),
                            dcc.Dropdown(id="t1-order", options=[
                                {"label": "Ndex — Lowest first", "value": "ndex-asc"},
                                {"label": "Ndex — Highest first", "value": "ndex-desc"},
                                {"label": "By Total (default)", "value": "total"}
                            ], value="ndex-asc", clearable=False)
                        ], md=4),
                        dbc.Col([
                            dbc.Label("Top-N"),
                            dcc.Input(id="t1-top-n", type="number", min=1, max=500, value=20)
                        ], md=2),
                        dbc.Col([], md=6)
                    ])
                ])
            ], className="mb-2 shadow"),

            dbc.Card(dbc.CardBody(html.Div(id="pokemon-table")), className="shadow")
        ]),
        dbc.Tab(label="� Chart", tab_id="chart", children=[
            dbc.Card([
                dbc.CardHeader("Chart Controls"),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col([
                            dbc.Label("X-axis"),
                            dcc.Dropdown(id="chart-x", options=[{"label": s.title(), "value": s} for s in stats + ["Total"]], value="attack", clearable=False)
                        ], md=3),
                        dbc.Col([
                            dbc.Label("Y-axis"),
                            dcc.Dropdown(id="chart-y", options=[{"label": s.title(), "value": s} for s in stats + ["Total"]], value="defense", clearable=False)
                        ], md=3),
                        dbc.Col([
                            dbc.Label("Filter by Type 1"),
                            dcc.Dropdown(id="chart-type1", options=[{"label": t, "value": t} for t in sorted(df["Type 1"].unique())], placeholder="All", clearable=True)
                        ], md=3),
                        dbc.Col([
                            dbc.Label("Top-N (by Total)"),
                            dcc.Input(id="chart-top-n", type="number", min=1, max=500, value=250)
                        ], md=3)
                    ])
                ])
            ], className="mb-3 shadow"),
            dbc.Card(dbc.CardBody(
                dbc.Row([
                    dbc.Col(dcc.Graph(id="cp-chart"), md=9),
                    dbc.Col(html.Div(id="hover-sprite", children=html.Div("Hover a point to see sprite", style={"textAlign":"center","color":"#666"})), md=3, style={"display":"flex","alignItems":"center","justifyContent":"center"})
                ])
            ), className="shadow")
        ]),
        
        dbc.Tab(label="🍩 Type Overview", tab_id="donut", children=[
            dbc.Card([
                dbc.CardHeader("Type overview: distribution and average strength"),
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col(dcc.Graph(figure=donut_fig, id="double-type-donut"), md=6),
                        dbc.Col(dcc.Graph(figure=type_summary_fig, id="type-summary"), md=6)
                    ], align="center")
                ])
            ], className="shadow")
        ])
    ])
], fluid=True)

# --- Callbacks ---


@callback(
    Output("pokemon-table", "children"),
    Input("t1-order", "value"),
    Input("t1-top-n", "value")
)
def update_table(order, top_n):
    df2 = df.copy()
    # ordering: ndex-asc, ndex-desc, total
    if order == "ndex-asc":
        df2 = df2.sort_values("#", ascending=True, na_position="last")
    elif order == "ndex-desc":
        df2 = df2.sort_values("#", ascending=False, na_position="last")
    else:
        df2 = df2.sort_values("Total", ascending=False)

    df_top = df2.head(int(top_n) if top_n is not None else 20)

    # table building (copied / adapted from previous implementation)
    def _pad_num(val):
        try:
            return f"#{int(val):04d}"
        except Exception:
            return str(val)

    def _type_cell(val):
        col = color_map.get(str(val).title(), "#CCCCCC")
        return html.Td(
            html.Span(str(val), style={
                "background": col,
                "color": "white" if col != "#CCCCCC" else "#111",
                "padding": "6px 10px",
                "borderRadius": "6px",
                "fontWeight": "700",
                "display": "inline-block",
                "marginRight": "6px"
            }),
            style={"textAlign": "center", "verticalAlign": "middle", "border": "none", "background": "none"}
        )

    table_header = [
        html.Th("Ndex", style={"background": "#4CAF50", "color": "#003300", "padding": "10px", "fontSize": "18px", "border": "3px solid #c62828", "borderRadius": "8px 8px 0 0"}),
        html.Th("Img", style={"background": "#4CAF50", "color": "#003300", "padding": "10px", "fontSize": "18px", "borderTop": "3px solid #c62828"}),
        html.Th("Pokemon", style={"background": "#4CAF50", "color": "#003300", "padding": "10px", "fontSize": "18px", "borderTop": "3px solid #c62828"}),
        html.Th("Type", style={"background": "#4CAF50", "color": "#003300", "padding": "10px", "fontSize": "18px", "borderTop": "3px solid #c62828"})
    ]

    rows = []
    popovers = []
    for _, row in df_top.iterrows():
        idx = _pad_num(row["#"]) if "#" in row.index and not pd.isna(row["#"]) else _pad_num(row.get("national_number", ""))
        pid_val = None
        try:
            pid_val = int(row["#"]) if "#" in row.index and not pd.isna(row["#"]) else int(row.get("national_number", None))
        except Exception:
            pid_val = None
        pid = str(pid_val) if pid_val is not None else idx

        sprite = get_sprite_url(pid_val) if pid_val is not None else ""
        img_id = {"type": "poke-img", "index": pid}

        name_cell = html.Td(row.get("Name", row.get("english_name", "")), style={"color": "#0b62d6", "textDecoration": "none", "fontSize": "16px", "padding": "12px 10px", "textAlign": "left"})
        t1 = row.get("Type 1", row.get("primary_type", ""))
        t2 = row.get("Type 2", row.get("secondary_type", ""))
        # enforce uniform row height and vertically center content
        rows.append(html.Tr([
            html.Td(idx, style={"padding": "12px 10px", "fontSize": "16px", "fontWeight": "600", "textAlign": "center", "verticalAlign": "middle"}),
            html.Td(html.Img(id=img_id, src=sprite, style={"height": "56px", "display": "block", "margin": "0 auto"}), style={"padding": "8px", "verticalAlign": "middle"}),
            html.Td(row.get("Name", row.get("english_name", "")), style={"color": "#0b62d6", "fontSize": "16px", "padding": "12px 10px", "textAlign": "left", "verticalAlign": "middle", "fontWeight": "600"}),
            html.Td([_type_cell(t1), _type_cell(t2)], style={"display": "flex", "gap": "6px", "justifyContent": "center", "alignItems": "center", "padding": "6px", "verticalAlign": "middle"})
        ], style={"border": "3px solid #c62828", "borderLeft": "6px solid #c62828", "height": "76px"}))

        desc = row.get("description", "") or row.get("Description", "") or ""
        classification = row.get("classification", "") or row.get("class", "") or ""
        jp = row.get("japanese_name", "") or row.get("japanese", "") or ""
        stats_block = []
        for s in ["hp", "attack", "defense", "sp_attack", "sp_defense", "speed", "Total"]:
            if s in row.index and not pd.isna(row[s]):
                stats_block.append(html.Div(f"{s.title()}: {int(row[s]) if pd.api.types.is_integer_dtype(type(row[s])) else row[s] }"))

        pop_content = dbc.Row([
            dbc.Col(html.Div([
                html.H5(f"{row.get('Name', row.get('english_name',''))}", style={"marginBottom":"6px"}),
                html.Small(f"({jp})", style={"display":"block","marginBottom":"8px","color":"#444"}),
                html.Div(classification, style={"fontStyle":"italic","color":"#666","marginBottom":"8px"}),
                html.Div(desc, style={"maxHeight":"260px","overflowY":"auto","paddingRight":"6px"}),
                html.Div(stats_block, style={"marginTop":"8px","fontWeight":"600", "fontSize":"13px"})
            ]), width=7),
            dbc.Col(html.Img(src=sprite, style={"maxHeight":"260px","display":"block","margin":"0 auto"}), width=5)
        ], className="g-0")

        pop = dbc.Popover(pop_content, target=img_id, trigger="hover", placement="right", style={"maxWidth":"640px","pointerEvents":"none"})
        popovers.append(pop)

    table = dbc.Table([html.Thead(html.Tr(table_header)), html.Tbody(rows)], striped=False, bordered=False, hover=True, responsive=True, style={"margin": "20px auto", "width": "760px", "fontSize": "16px", "borderCollapse": "separate", "borderSpacing": "0", "boxShadow": "0 6px 18px rgba(0,0,0,0.08)"})

    return html.Div([table] + popovers, style={"display": "flex", "justifyContent": "center"})


@callback(
    Output("cp-chart", "figure"),
    Input("chart-x", "value"),
    Input("chart-y", "value"),
    Input("chart-type1", "value"),
    Input("chart-top-n", "value")
)
def update_chart(chart_x, chart_y, chart_type1, chart_top_n):
    dfc = df.copy()
    if chart_type1:
        dfc = dfc[dfc["Type 1"] == chart_type1]
    dfc = dfc.sort_values("Total", ascending=False)
    dfc = dfc.head(int(chart_top_n) if chart_top_n is not None else 250)

    # fallback if chosen axis doesn't exist
    if chart_x not in dfc.columns or chart_y not in dfc.columns:
        return px.scatter(title="Invalid axis selection")

    # include the pokedex number as custom_data so hoverData can be used to fetch sprite
    fig = px.scatter(dfc, x=chart_x, y=chart_y, color="Type 1", hover_data=["Name", "#", "Total"], custom_data=["#"], template="plotly_white")
    # disable the default hover tooltip popup while keeping hoverData events
    fig.update_traces(hovertemplate="")
    fig.update_layout(title=f"{chart_y.title()} vs {chart_x.title()} (Top {chart_top_n})")
    return fig


@callback(
    Output("hover-sprite", "children"),
    Input("cp-chart", "hoverData")
)
def show_hover_sprite(hoverData):
    # Show the sprite image for the hovered point. hoverData includes customdata (the pokedex number) because update_chart sets custom_data=["#"].
    if not hoverData:
        return html.Div("Hover a point to see sprite", style={"textAlign": "center", "color": "#666"})
    try:
        pts = hoverData.get("points", [])
        if not pts:
            return ""
        cd = pts[0].get("customdata")
        ndex = None
        if cd and len(cd) > 0:
            ndex = cd[0]
        else:
            # fallback try to get point's x/y text or hovertext
            ndex = pts[0].get("hovertext")

        if ndex is None:
            return ""

        # Build a richer info panel: large sprite + name + JP name + classification + description + styled type badges + stats
        try:
            # get pokedex id robustly
            nid = None
            try:
                nid_val = pd.to_numeric(ndex, errors="coerce")
                if pd.notna(nid_val):
                    nid = int(nid_val)
            except Exception:
                nid = None

            # find the row in the dataframe
            row = None
            if nid is not None and "#" in df.columns:
                r = df[df["#"] == nid]
                if not r.empty:
                    row = r.iloc[0]
            # fallback: try to match by name in hovertext
            if row is None:
                hover_name = pts[0].get("hovertext") or pts[0].get("text")
                if hover_name:
                    r2 = df[df["Name"].str.contains(str(hover_name), case=False, na=False)]
                    if not r2.empty:
                        row = r2.iloc[0]

            # sprite url
            img_url = get_sprite_url(nid) if nid is not None else (get_sprite_url(row["#"]) if row is not None and "#" in row.index and pd.notna(row["#"]) else None)

            # build type badges (styled similar to table)
            def _type_badge(t):
                col = color_map.get(str(t).title(), "#CCCCCC")
                return html.Span(str(t), style={
                    "background": col,
                    "color": "white" if col != "#CCCCCC" else "#111",
                    "padding": "6px 10px",
                    "borderRadius": "6px",
                    "fontWeight": "700",
                    "display": "inline-block",
                    "marginRight": "6px"
                })

            # stats block
            stats_block = []
            if row is not None:
                for s in ["hp", "attack", "defense", "sp_attack", "sp_defense", "speed", "Total"]:
                    if s in row.index and not pd.isna(row[s]):
                        stats_block.append(html.Div(f"{s.title()}: {int(row[s]) if pd.api.types.is_integer_dtype(type(row[s])) else row[s]}"))

            # description and classification
            desc = (row.get("description", "") if row is not None else "") or (row.get("Description", "") if row is not None else "") or ""
            classification = (row.get("classification", "") if row is not None else "") or (row.get("class", "") if row is not None else "") or ""
            jp = (row.get("japanese_name", "") if row is not None else "") or (row.get("japanese", "") if row is not None else "") or ""

            # Compose the panel
            left = html.Div([html.Img(src=img_url, style={"maxHeight": "320px", "display": "block", "margin": "0 auto"})], style={"textAlign": "center"})
            right_children = []
            # name
            if row is not None:
                right_children.append(html.H4(row.get("Name", ""), style={"marginBottom": "6px"}))
            elif nid is not None:
                right_children.append(html.H4(f"#{nid}", style={"marginBottom": "6px"}))
            # japanese name and classification
            if jp:
                right_children.append(html.Small(f"({jp})", style={"display": "block", "color": "#444", "marginBottom": "6px"}))
            if classification:
                right_children.append(html.Div(classification, style={"fontStyle": "italic", "color": "#666", "marginBottom": "8px"}))
            # types
            t1 = row.get("Type 1") if row is not None else None
            t2 = row.get("Type 2") if row is not None else None
            if t1 or t2:
                badges = []
                if t1:
                    badges.append(_type_badge(t1))
                if t2 and str(t2).lower() not in ["none", "nan"]:
                    badges.append(_type_badge(t2))
                right_children.append(html.Div(badges, style={"marginBottom": "8px"}))
            # description (scrollable)
            if desc:
                right_children.append(html.Div(desc, style={"maxHeight": "160px", "overflowY": "auto", "paddingRight": "6px", "color": "#111", "marginBottom": "8px"}))
            # stats
            if stats_block:
                right_children.append(html.Div(stats_block, style={"fontWeight": "600", "fontSize": "13px"}))

            right = html.Div(right_children, style={"paddingLeft": "12px"})

            panel = dbc.Row([dbc.Col(left, width=5), dbc.Col(right, width=7)], className="g-0")
            return panel
        except Exception:
            return html.Div("", style={"textAlign": "center"})
    except Exception:
        return ""

if __name__ == "__main__":
    app.run(debug=True)
