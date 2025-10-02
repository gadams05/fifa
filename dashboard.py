"""
EA Sports FC Player Dashboard
Interactive dashboard for viewing and searching player stats
"""

import dash
from dash import dcc, html, Input, Output, State
import plotly.graph_objects as go
import mysql.connector
from config import Config
import pandas as pd
import os
import base64

# Initialize Dash app
app = dash.Dash(__name__)
app.title = "EA FC 26 Player Stats"

# Add custom CSS for dropdown styling and modern font
app.index_string = '''
<!DOCTYPE html>
<html>
    <head>
        {%metas%}
        <title>{%title%}</title>
        {%favicon%}
        {%css%}
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;900&display=swap" rel="stylesheet">
        <script src="https://d3js.org/d3.v7.min.js"></script>
        <style>
            * {
                font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            }

            body {
                background-color: #0d1117 !important;
                margin: 0;
                padding: 0;
            }

            /* Fix dropdown menu styling */
            .Select-menu-outer {
                background-color: #161b22 !important;
                border: 1px solid #30363d !important;
                border-radius: 8px !important;
                margin-top: 4px !important;
            }

            .Select-menu {
                max-height: 400px !important;
            }

            .Select-option {
                background-color: #161b22 !important;
                color: #c9d1d9 !important;
                padding: 12px 16px !important;
                font-size: 15px !important;
                border-bottom: 1px solid #30363d !important;
            }

            .Select-option:hover,
            .Select-option.is-focused {
                background-color: #1c2128 !important;
                color: #58a6ff !important;
            }

            .Select-option.is-selected {
                background-color: #58a6ff !important;
                color: #0d1117 !important;
                font-weight: 600 !important;
            }

            /* Fix input styling */
            .Select-input > input {
                color: #c9d1d9 !important;
            }

            .Select-placeholder,
            .Select--single > .Select-control .Select-value {
                color: #8b949e !important;
            }

            .Select-value-label {
                color: #c9d1d9 !important;
            }

            /* Fix dropdown arrow */
            .Select-arrow-zone {
                padding-right: 8px !important;
            }

            .Select-arrow {
                border-color: #8b949e transparent transparent !important;
            }

            .is-open .Select-arrow {
                border-color: transparent transparent #8b949e !important;
            }
        </style>
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>
'''

# Dark theme colors
THEME = {
    'background': '#0d1117',
    'card_bg': '#161b22',
    'card_border': '#30363d',
    'text_primary': '#c9d1d9',
    'text_secondary': '#8b949e',
    'accent_blue': '#58a6ff',
    'accent_gold': '#ffd700',
    'accent_green': '#3fb950',
    'accent_purple': '#a371f7',
    'header_bg': '#1c2128',
}

# Database connection helper
def get_db_connection():
    """Create and return a database connection"""
    return mysql.connector.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME
    )

# Fetch player list for search suggestions
def get_all_players():
    """Get list of all players for search dropdown"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT player_id, CONCAT(first_name, ' ', last_name) as full_name,
               club, overall_rating, position
        FROM players
        ORDER BY overall_rating DESC, last_name, first_name
    """)
    players = cursor.fetchall()
    cursor.close()
    conn.close()
    return players

# Fetch detailed player data
def get_player_details(player_id):
    """Get comprehensive player data"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Basic player info
    cursor.execute("""
        SELECT * FROM players WHERE player_id = %s
    """, (player_id,))
    player = cursor.fetchone()

    if not player:
        cursor.close()
        conn.close()
        return None

    # Attributes
    cursor.execute("""
        SELECT * FROM player_attributes WHERE player_id = %s
    """, (player_id,))
    attributes = cursor.fetchone()

    # Playstyles
    cursor.execute("""
        SELECT ps.name, ps.is_plus, ps.category
        FROM player_playstyles pp
        JOIN playstyles ps ON pp.playstyle_id = ps.id
        WHERE pp.player_id = %s
        ORDER BY ps.is_plus DESC, ps.name
    """, (player_id,))
    playstyles = cursor.fetchall()

    # Alternative positions
    cursor.execute("""
        SELECT position FROM player_alt_positions
        WHERE player_id = %s
        ORDER BY position
    """, (player_id,))
    alt_positions = cursor.fetchall()

    cursor.close()
    conn.close()

    return {
        'player': player,
        'attributes': attributes,
        'playstyles': playstyles,
        'alt_positions': alt_positions
    }

# Get player card image
def get_player_card_path(player_id):
    """Check if player card exists and return path"""
    card_path = f"assets/cards/{player_id}.png"
    if os.path.exists(card_path):
        return f"/assets/cards/{player_id}.png"
    return None

# Create interactive radar chart for attributes
def create_attribute_radar(attributes):
    """Create an interactive radar chart for player attributes using Plotly"""
    import plotly.graph_objects as go

    if not attributes:
        return html.Div("No attributes available", style={'color': THEME['text_secondary']})

    # Main attribute categories
    categories = ['Pace', 'Shooting', 'Passing', 'Dribbling', 'Defending', 'Physicality']
    values = [
        attributes.get('pace', 0),
        attributes.get('shooting', 0),
        attributes.get('passing', 0),
        attributes.get('dribbling', 0),
        attributes.get('defending', 0),
        attributes.get('physicality', 0)
    ]

    # Create Plotly radar chart
    fig = go.Figure()

    fig.add_trace(go.Scatterpolar(
        r=values,
        theta=categories,
        fill='toself',
        fillcolor='rgba(88, 166, 255, 0.3)',
        line=dict(color='#58a6ff', width=3),
        marker=dict(
            size=10,
            color='#58a6ff',
            line=dict(color='#fff', width=2)
        ),
        hovertemplate='<b>%{theta}</b><br>Rating: %{r}<extra></extra>',
        name=''
    ))

    fig.update_layout(
        polar=dict(
            bgcolor=THEME['card_bg'],
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                gridcolor='#30363d',
                tickfont=dict(color='#8b949e', size=10),
                tickcolor='#8b949e'
            ),
            angularaxis=dict(
                gridcolor='#30363d',
                linecolor='#30363d',
                tickfont=dict(color='#c9d1d9', size=14, family='Inter'),
                tickcolor='#c9d1d9'
            )
        ),
        showlegend=False,
        paper_bgcolor=THEME['card_bg'],
        plot_bgcolor=THEME['card_bg'],
        margin=dict(l=80, r=80, t=50, b=50),
        height=400,
        hoverlabel=dict(
            bgcolor='#1c2128',
            font_size=14,
            font_family='Inter',
            font_color='#ffd700',
            bordercolor='#ffd700'
        )
    )

    return dcc.Graph(
        figure=fig,
        config={'displayModeBar': False},
        style={'height': '400px'}
    )

# Create detailed attributes table
def create_attributes_table(attributes):
    """Create a detailed breakdown of all attributes"""
    if not attributes:
        return html.Div("No attributes data available", style={'color': THEME['text_secondary']})

    # Group attributes by category
    attr_groups = {
        'Pace': ['acceleration', 'sprint_speed'],
        'Shooting': ['positioning', 'finishing', 'shot_power', 'long_shots', 'volleys', 'penalties'],
        'Passing': ['vision', 'crossing', 'free_kick_accuracy', 'short_passing', 'long_passing', 'curve'],
        'Dribbling': ['agility', 'balance', 'reactions', 'ball_control', 'dribbling_stat', 'composure'],
        'Defending': ['interceptions', 'heading_accuracy', 'defensive_awareness', 'standing_tackle', 'sliding_tackle'],
        'Physicality': ['jumping', 'stamina', 'strength', 'aggression']
    }

    sections = []
    for category, attrs in attr_groups.items():
        rows = []
        for attr in attrs:
            value = attributes.get(attr, 'N/A')
            if value != 'N/A':
                # Format attribute name
                display_name = attr.replace('_', ' ').title()
                if attr == 'dribbling_stat':
                    display_name = 'Dribbling'

                rows.append(html.Tr([
                    html.Td(display_name, style={'padding': '6px 12px', 'color': THEME['text_secondary']}),
                    html.Td(str(value), style={
                        'padding': '6px 12px',
                        'fontWeight': 'bold',
                        'textAlign': 'right',
                        'color': THEME['accent_blue'],
                        'fontSize': '16px'
                    })
                ]))

        if rows:
            sections.append(html.Div([
                html.H4(category, style={
                    'marginTop': '15px',
                    'marginBottom': '8px',
                    'color': THEME['accent_blue'],
                    'fontSize': '18px'
                }),
                html.Table(rows, style={
                    'width': '100%',
                    'fontSize': '14px',
                    'borderCollapse': 'collapse'
                })
            ]))

    return html.Div(sections)

# Layout
app.layout = html.Div([
    html.Div([
        # Header with Logo and Search
        html.Div([
            # Title at top
            html.H1("EA SPORTS FC 26 PLAYER DATABASE",
                   style={
                       'textAlign': 'center',
                       'color': THEME['accent_gold'],
                       'marginBottom': '30px',
                       'fontSize': '42px',
                       'fontWeight': '900',
                       'letterSpacing': '2px',
                       'textShadow': '0 0 20px rgba(255, 215, 0, 0.3)'
                   }),

            # Logo and Search side by side
            html.Div([
                # Logo on the left
                html.Div([
                    html.Img(
                        src='/assets/logo.png',
                        style={
                            'width': '100%',
                            'maxWidth': '450px',
                            'height': 'auto',
                            'borderRadius': '12px'
                        }
                    )
                ], style={
                    'flex': '1',
                    'marginRight': '30px',
                    'display': 'flex',
                    'alignItems': 'center'
                }),

                # Search on the right
                html.Div([
                    html.Label("Search Player:",
                              style={
                                  'fontSize': '18px',
                                  'fontWeight': 'bold',
                                  'color': THEME['text_primary'],
                                  'marginBottom': '10px',
                                  'display': 'block'
                              }),
                    dcc.Dropdown(
                        id='player-dropdown',
                        options=[],
                        placeholder="Type to search for a player...",
                        style={
                            'width': '100%',
                            'backgroundColor': THEME['card_bg'],
                            'color': THEME['text_primary']
                        }
                    ),
                ], style={
                    'flex': '1',
                    'display': 'flex',
                    'flexDirection': 'column',
                    'justifyContent': 'center'
                })
            ], style={
                'display': 'flex',
                'alignItems': 'center',
                'gap': '30px'
            })
        ], style={
            'backgroundColor': THEME['header_bg'],
            'padding': '30px',
            'borderRadius': '12px',
            'marginBottom': '30px',
            'border': f'1px solid {THEME["card_border"]}'
        }),

        # Player details container
        html.Div(id='player-details'),

    ], style={
        'maxWidth': '1600px',
        'margin': '0 auto',
        'padding': '20px',
        'backgroundColor': THEME['background'],
        'minHeight': '100vh'
    })
], style={'backgroundColor': THEME['background']})

# Callback to populate dropdown
@app.callback(
    Output('player-dropdown', 'options'),
    Input('player-dropdown', 'search_value')
)
def update_dropdown(search_value):
    """Update dropdown options based on search"""
    players = get_all_players()
    return [
        {
            'label': f"{p['full_name']} ({p['overall_rating']}) - {p['position']} - {p['club']}",
            'value': p['player_id']
        }
        for p in players
    ]

# Callback to display player details
@app.callback(
    Output('player-details', 'children'),
    Input('player-dropdown', 'value')
)
def display_player(player_id):
    """Display detailed player information"""
    if not player_id:
        return html.Div([
            html.Div([
                html.H3("⚽ Welcome to the EA FC 26 Player Dashboard",
                       style={'textAlign': 'center', 'color': THEME['text_primary'], 'marginBottom': '15px'}),
                html.P("Search for a player above to view their detailed stats, attributes, and playstyles.",
                       style={'textAlign': 'center', 'color': THEME['text_secondary'], 'fontSize': '16px'})
            ], style={
                'marginTop': '100px',
                'backgroundColor': THEME['card_bg'],
                'padding': '40px',
                'borderRadius': '12px',
                'border': f'1px solid {THEME["card_border"]}'
            })
        ])

    data = get_player_details(player_id)
    if not data:
        return html.Div("Player not found",
                       style={'color': '#ff6b6b', 'textAlign': 'center', 'fontSize': '20px'})

    player = data['player']
    attributes = data['attributes']
    playstyles = data['playstyles']
    alt_positions = data['alt_positions']

    # Separate playstyles into regular and plus
    playstyles_plus = [p for p in playstyles if p['is_plus']]
    playstyles_regular = [p for p in playstyles if not p['is_plus']]

    # Check for player card image
    card_path = get_player_card_path(player_id)

    return html.Div([
        # Header with player name, rating, and card
        html.Div([
            # Player Card Image (if available)
            html.Div([
                html.Img(src=card_path,
                        style={
                            'maxWidth': '280px',
                            'height': 'auto',
                            'borderRadius': '12px',
                            'boxShadow': '0 8px 32px rgba(255, 215, 0, 0.3)'
                        }) if card_path else html.Div(
                    "No Card Image",
                    style={
                        'width': '200px',
                        'height': '280px',
                        'backgroundColor': THEME['card_bg'],
                        'border': f'2px dashed {THEME["card_border"]}',
                        'borderRadius': '12px',
                        'display': 'flex',
                        'alignItems': 'center',
                        'justifyContent': 'center',
                        'color': THEME['text_secondary']
                    }
                )
            ], style={'textAlign': 'center', 'marginBottom': '20px'}),

            # Player Name and Rating
            html.Div([
                html.H2(f"{player['first_name']} {player['last_name']}",
                       style={
                           'color': THEME['text_primary'],
                           'fontSize': '38px',
                           'fontWeight': 'bold',
                           'marginBottom': '10px',
                           'textAlign': 'center'
                       }),
                html.Div([
                    html.Span(f"{player['overall_rating']}",
                             style={
                                 'fontSize': '64px',
                                 'fontWeight': 'bold',
                                 'color': THEME['accent_gold'],
                                 'padding': '15px 30px',
                                 'borderRadius': '12px',
                                 'backgroundColor': THEME['header_bg'],
                                 'border': f'3px solid {THEME["accent_gold"]}',
                                 'boxShadow': f'0 0 30px rgba(255, 215, 0, 0.4)',
                                 'display': 'inline-block'
                             }),
                ], style={'textAlign': 'center', 'marginBottom': '10px'}),
                html.Div(f"{player['position']} • {player['club']}", style={
                    'textAlign': 'center',
                    'color': THEME['text_secondary'],
                    'fontSize': '18px'
                })
            ])
        ], style={
            'backgroundColor': THEME['card_bg'],
            'padding': '30px',
            'borderRadius': '12px',
            'marginBottom': '30px',
            'border': f'1px solid {THEME["card_border"]}'
        }),

        # Three column layout
        html.Div([
            # Left column - Basic info
            html.Div([
                # Basic Info Card
                html.Div([
                    html.H3("Basic Information",
                           style={
                               'color': THEME['accent_blue'],
                               'borderBottom': f'3px solid {THEME["accent_blue"]}',
                               'paddingBottom': '12px',
                               'marginBottom': '20px',
                               'fontSize': '22px'
                           }),
                    html.Table([
                        html.Tr([
                            html.Td("Position:", style={
                                'fontWeight': 'bold',
                                'width': '150px',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(player['position'], style={
                                'padding': '8px',
                                'color': THEME['text_primary']
                            })
                        ]),
                        html.Tr([
                            html.Td("Club:", style={
                                'fontWeight': 'bold',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(player['club'] or 'N/A', style={
                                'padding': '8px',
                                'color': THEME['text_primary']
                            })
                        ]),
                        html.Tr([
                            html.Td("League:", style={
                                'fontWeight': 'bold',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(player['league'] or 'N/A', style={
                                'padding': '8px',
                                'color': THEME['text_primary']
                            })
                        ]),
                        html.Tr([
                            html.Td("Nationality:", style={
                                'fontWeight': 'bold',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(player['nationality'] or 'N/A', style={
                                'padding': '8px',
                                'color': THEME['text_primary']
                            })
                        ]),
                        html.Tr([
                            html.Td("Age:", style={
                                'fontWeight': 'bold',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(str(player['age']) if player['age'] else 'N/A', style={
                                'padding': '8px',
                                'color': THEME['text_primary']
                            })
                        ]),
                        html.Tr([
                            html.Td("Height:", style={
                                'fontWeight': 'bold',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(player['height_display'] or 'N/A', style={
                                'padding': '8px',
                                'color': THEME['text_primary']
                            })
                        ]),
                        html.Tr([
                            html.Td("Weight:", style={
                                'fontWeight': 'bold',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(player['weight_display'] or 'N/A', style={
                                'padding': '8px',
                                'color': THEME['text_primary']
                            })
                        ]),
                        html.Tr([
                            html.Td("Preferred Foot:", style={
                                'fontWeight': 'bold',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(player['preferred_foot'] or 'N/A', style={
                                'padding': '8px',
                                'color': THEME['text_primary']
                            })
                        ]),
                        html.Tr([
                            html.Td("Weak Foot:", style={
                                'fontWeight': 'bold',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(f"{player['weak_foot']}★" if player['weak_foot'] else 'N/A', style={
                                'padding': '8px',
                                'color': THEME['accent_gold']
                            })
                        ]),
                        html.Tr([
                            html.Td("Skill Moves:", style={
                                'fontWeight': 'bold',
                                'padding': '8px',
                                'color': THEME['text_secondary']
                            }),
                            html.Td(f"{player['skill_moves']}★" if player['skill_moves'] else 'N/A', style={
                                'padding': '8px',
                                'color': THEME['accent_gold']
                            })
                        ]),
                    ], style={'width': '100%', 'fontSize': '16px'})
                ], style={
                    'backgroundColor': THEME['card_bg'],
                    'padding': '25px',
                    'borderRadius': '12px',
                    'marginBottom': '20px',
                    'border': f'1px solid {THEME["card_border"]}'
                }),

                # Alternative Positions
                html.Div([
                    html.H3("Alternative Positions",
                           style={
                               'color': THEME['accent_blue'],
                               'borderBottom': f'3px solid {THEME["accent_blue"]}',
                               'paddingBottom': '12px',
                               'marginBottom': '15px',
                               'fontSize': '22px'
                           }),
                    html.Div([
                        html.Span(pos['position'], style={
                            'display': 'inline-block',
                            'backgroundColor': THEME['accent_blue'],
                            'color': THEME['background'],
                            'padding': '8px 18px',
                            'margin': '5px',
                            'borderRadius': '8px',
                            'fontWeight': 'bold',
                            'fontSize': '16px'
                        }) for pos in alt_positions
                    ] if alt_positions else [html.P("No alternative positions",
                                                     style={'color': THEME['text_secondary']})])
                ], style={
                    'backgroundColor': THEME['card_bg'],
                    'padding': '25px',
                    'borderRadius': '12px',
                    'border': f'1px solid {THEME["card_border"]}'
                }),

            ], style={'width': '32%', 'display': 'inline-block', 'verticalAlign': 'top'}),

            # Middle column - Radar and PlayStyles
            html.Div([
                # Attributes Radar Chart
                html.Div([
                    html.H3("Attribute Overview",
                           style={
                               'color': THEME['accent_blue'],
                               'borderBottom': f'3px solid {THEME["accent_blue"]}',
                               'paddingBottom': '12px',
                               'marginBottom': '15px',
                               'fontSize': '22px'
                           }),
                    create_attribute_radar(attributes)
                ], style={
                    'backgroundColor': THEME['card_bg'],
                    'padding': '25px',
                    'borderRadius': '12px',
                    'marginBottom': '20px',
                    'border': f'1px solid {THEME["card_border"]}'
                }),

                # PlayStyles+ Section
                html.Div([
                    html.H3("PlayStyle+",
                           style={
                               'color': THEME['accent_gold'],
                               'borderBottom': f'3px solid {THEME["accent_gold"]}',
                               'paddingBottom': '12px',
                               'marginBottom': '15px',
                               'fontSize': '22px'
                           }),
                    html.Div([
                        html.Span(ps['name'], style={
                            'fontSize': '16px',
                            'fontWeight': 'bold',
                            'color': THEME['accent_gold'],
                            'backgroundColor': THEME['header_bg'],
                            'padding': '10px 18px',
                            'borderRadius': '8px',
                            'display': 'inline-block',
                            'margin': '5px',
                            'border': f'2px solid {THEME["accent_gold"]}',
                            'boxShadow': '0 0 15px rgba(255, 215, 0, 0.3)'
                        }) for ps in playstyles_plus
                    ] if playstyles_plus else [html.P("No PlayStyle+",
                                                       style={'color': THEME['text_secondary']})])
                ], style={
                    'backgroundColor': THEME['card_bg'],
                    'padding': '25px',
                    'borderRadius': '12px',
                    'marginBottom': '20px',
                    'border': f'1px solid {THEME["card_border"]}'
                }),

                # Regular PlayStyles Section
                html.Div([
                    html.H3("PlayStyles",
                           style={
                               'color': THEME['accent_green'],
                               'borderBottom': f'3px solid {THEME["accent_green"]}',
                               'paddingBottom': '12px',
                               'marginBottom': '15px',
                               'fontSize': '22px'
                           }),
                    html.Div([
                        html.Span(ps['name'], style={
                            'display': 'inline-block',
                            'backgroundColor': THEME['accent_green'],
                            'color': THEME['background'],
                            'padding': '8px 15px',
                            'margin': '5px',
                            'borderRadius': '8px',
                            'fontSize': '14px',
                            'fontWeight': '600'
                        }) for ps in playstyles_regular
                    ] if playstyles_regular else [html.P("No regular playstyles",
                                                          style={'color': THEME['text_secondary']})])
                ], style={
                    'backgroundColor': THEME['card_bg'],
                    'padding': '25px',
                    'borderRadius': '12px',
                    'border': f'1px solid {THEME["card_border"]}'
                }),

            ], style={'width': '32%', 'display': 'inline-block', 'verticalAlign': 'top', 'marginLeft': '2%'}),

            # Right column - Detailed Attributes
            html.Div([
                html.Div([
                    html.H3("Detailed Attributes",
                           style={
                               'color': THEME['accent_purple'],
                               'borderBottom': f'3px solid {THEME["accent_purple"]}',
                               'paddingBottom': '12px',
                               'marginBottom': '15px',
                               'fontSize': '22px'
                           }),
                    create_attributes_table(attributes)
                ], style={
                    'backgroundColor': THEME['card_bg'],
                    'padding': '25px',
                    'borderRadius': '12px',
                    'border': f'1px solid {THEME["card_border"]}'
                }),

            ], style={'width': '32%', 'display': 'inline-block', 'verticalAlign': 'top', 'marginLeft': '2%'}),

        ]),

        # Footer with player ID
        html.Div([
            html.P(f"Player ID: {player['player_id']} | Last Updated: {player['updated_at']}",
                   style={
                       'textAlign': 'center',
                       'color': THEME['text_secondary'],
                       'fontSize': '12px',
                       'marginTop': '30px'
                   })
        ])
    ])

if __name__ == '__main__':
    print("Starting EA FC 26 Player Dashboard...")
    print("Dashboard URL: http://127.0.0.1:8050")
    print("Press CTRL+C to quit")
    app.run_server(debug=True, host='127.0.0.1', port=8050)
