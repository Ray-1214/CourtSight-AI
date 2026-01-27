import argparse
import json
import os
import pandas as pd
import numpy as np
from scipy.signal import argrelextrema

def load_data(ball_csv, players_csv):
    # 1. Load Ball Data
    df_ball = pd.read_csv(ball_csv)
    if "x_orig" not in df_ball.columns:
        df_ball["x_orig"] = df_ball["x_small"]
        df_ball["y_orig"] = df_ball["y_small"]
    
    # 補值
    df_ball["x"] = df_ball["x_orig"].interpolate(method='linear', limit_direction='both')
    df_ball["y"] = df_ball["y_orig"].interpolate(method='linear', limit_direction='both')
    
    # 2. Load Players Data
    df_players = None
    frame_height = 1080 # Default fallback
    
    if players_csv and os.path.exists(players_csv):
        df_players = pd.read_csv(players_csv)
        df_players = df_players.set_index("frame").reindex(df_ball["frame"]).reset_index()
        
        # 動態計算畫面高度
        max_y = df_players["near_y2"].max()
        if not np.isnan(max_y):
            frame_height = max_y * 1.05 
            
    return df_ball, df_players, frame_height

def is_player_at_baseline(player_row, server_side, frame_height):
    """
    檢查發球者是否站在底線區域 (更嚴格版)。
    """
    if server_side == "unknown":
        return False 

    if server_side == "near":
        # 近端球員：腳底 (bc_y) 必須非常靠近畫面底部
        # 嚴格化：> 85% 高度 (原本 75%)
        py = player_row["near_bc_y"]
        if np.isnan(py): return False
        return py > (frame_height * 0.85) 

    elif server_side == "far":
        # 遠端球員：腳底必須非常靠近畫面頂部
        # 嚴格化：< 20% 高度 (原本 35%)
        py = player_row["far_bc_y"]
        if np.isnan(py): return False
        return py < (frame_height * 0.20)
    
    return False

def detect_serves(df_ball, df_players, frame_height, args):
    hit_thresh = args.hit_thresh
    still_thresh = args.still_thresh
    min_event_gap = args.min_event_gap 

    # A. 計算球速
    dx = df_ball["x"].diff()
    dy = df_ball["y"].diff()
    df_ball["velocity"] = np.sqrt(dx**2 + dy**2)
    df_ball["vel_smooth"] = df_ball["velocity"].rolling(window=3, center=True).mean().fillna(0)

    # B. 找擊球點 (Local Maxima)
    order = 5
    peaks_idx = argrelextrema(df_ball["vel_smooth"].values, np.greater, order=order)[0]
    
    candidates = []
    
    for hit_idx in peaks_idx:
        hit_vel = df_ball.loc[hit_idx, "vel_smooth"]
        if hit_vel < hit_thresh:
            continue
            
        frame_hit = int(df_ball.loc[hit_idx, "frame"])
        
        # --- 1. 判斷發球方 (Server Side) ---
        server_side = "unknown"
        if df_players is not None:
            row_p = df_players.iloc[hit_idx]
            bx, by = df_ball.loc[hit_idx, "x_orig"], df_ball.loc[hit_idx, "y_orig"]
            
            # 計算距離
            dist_near = np.hypot(bx - row_p["near_bc_x"], by - row_p["near_bc_y"]) if not np.isnan(row_p["near_bc_x"]) else 9999
            dist_far = np.hypot(bx - row_p["far_bc_x"], by - row_p["far_bc_y"]) if not np.isnan(row_p["far_bc_x"]) else 9999
            
            # 距離門檻 (Pixels)
            proximity_thresh = 200 
            
            if dist_near < dist_far and dist_near < proximity_thresh:
                server_side = "near"
            elif dist_far < dist_near and dist_far < proximity_thresh:
                server_side = "far"
        
        # --- 2. [嚴格] 位置過濾 ---
        if df_players is not None:
            if not is_player_at_baseline(df_players.iloc[hit_idx], server_side, frame_height):
                continue 

        # --- 3. 找發球前靜止 (Start) ---
        search_range = range(max(0, hit_idx - 50), hit_idx)
        start_frame = None
        if len(search_range) > 0:
            sub_vel = df_ball.loc[search_range, "vel_smooth"]
            min_idx = sub_vel.idxmin()
            if df_ball.loc[min_idx, "vel_smooth"] < still_thresh:
                start_frame = int(df_ball.loc[min_idx, "frame"])
        
        # --- 4. 找落地 (Bounce) ---
        bounce_frame = None
        bounce_xy = None
        future_range = range(hit_idx + 1, min(len(df_ball), hit_idx + 60))
        for f_idx in future_range:
            curr_dy = dy[f_idx]
            prev_dy = dy[f_idx-1]
            if prev_dy > 0 and curr_dy < 0: 
                bounce_frame = int(df_ball.loc[f_idx, "frame"])
                bounce_xy = [float(df_ball.loc[f_idx, "x_orig"]), float(df_ball.loc[f_idx, "y_orig"])]
                break
        
        candidates.append({
            "serve_start_frame": start_frame if start_frame else frame_hit - 10,
            "hit_frame": frame_hit,
            "first_bounce_frame": bounce_frame,
            "bounce_xy": bounce_xy,
            "server_side": server_side
        })

    # --- 5. [嚴格] 時間分群 (Rally Filter) ---
    final_events = []
    last_hit_frame = -9999
    
    for ev in candidates:
        # 檢查是否過了「不反應期」
        if ev["hit_frame"] - last_hit_frame > min_event_gap:
            final_events.append(ev)
            last_hit_frame = ev["hit_frame"]
            
    return final_events

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ball_csv", required=True)
    ap.add_argument("--players_csv", default=None)
    ap.add_argument("--output_json", default="VideoOutput/serve_events.json")
    
    # 參數調整區
    ap.add_argument("--hit_thresh", type=float, default=18.0, help="擊球速度門檻")
    ap.add_argument("--still_thresh", type=float, default=6.0, help="拋球靜止速度門檻")
    
    # 預設改為 300 (約 10 秒)，適合大部分短影片
    ap.add_argument("--min_event_gap", type=int, default=300, help="最小發球間隔(幀)，用來過濾回擊")
    
    args = ap.parse_args()

    out_dir = os.path.dirname(args.output_json) or "."
    if not os.path.exists(out_dir): os.makedirs(out_dir)

    print(f"[INFO] Loading data...")
    df_ball, df_players, H = load_data(args.ball_csv, args.players_csv)
    print(f"[INFO] Frame Height Ref: {H:.1f}")
    
    print(f"[INFO] Detecting serves (Gap={args.min_event_gap})...")
    events = detect_serves(df_ball, df_players, H, args)
    
    print(f"[INFO] Found {len(events)} serve events.")
    for i, ev in enumerate(events):
        print(f"  Event {i+1}: {ev['server_side']} side, Hit@{ev['hit_frame']}, Bounce@{ev['first_bounce_frame']}")

    with open(args.output_json, 'w') as f:
        json.dump(events, f, indent=4)
    print(f"[INFO] Saved to {args.output_json}")

if __name__ == "__main__":
    main()