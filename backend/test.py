

import os

from utils.video_utils import (
    read_video,
    save_video,
    get_video_fps,
)

from trackers.player_tracker import PlayerTracker
from trackers.ball_tracker import BallTracker      # ← 新增：球追蹤
from detectors.detect_players import serialize_player_frames
from detectors.detect_ball import save_video_info_json
from court_line_detector.court_line_detector import CourtLineDetector
from homography.court_homography import (
    compute_homography,
    project_player_positions,
    project_ball_positions,
    build_world_frames,
    save_world_coordinate_json,
    render_minicourt_video,
)
from analysis.ball_speed import update_ball_speed
from event.racket_contact_detector import detect_racket_contacts
from event.bounce_detector import detect_bounces


def main():
    # ===== 路徑設定 =====
    base_dir = os.path.dirname(os.path.abspath(__file__))
    input_path = os.path.join(base_dir, "videos", "input_videos", "input_video1.mp4")
    output_path = os.path.join(base_dir, "videos", "output_videos", "output_video1.mp4")

    ball_model_path = os.path.join(base_dir, "models", "best_ball_detect_model.pt")  # ← 球模型路徑
    
    if not os.path.exists(input_path):
        print("影片不存在:", input_path)
        return

    print(f"讀取影片中: {input_path}")
    video_frames = read_video(input_path)
    fps = get_video_fps(input_path)
    print(f"總影格數: {len(video_frames)} / FPS = {fps}")

    # ===== 1. Player Tracking =====
    print("執行 Player Tracking...")
    player_tracker = PlayerTracker(model_path="yolo11s.pt", conf=0.25)
    player_detections = player_tracker.detect_and_track_frames(video_frames)

    # ===== 2. Court Line Detection =====
    print("執行 Court Line Detection...")
    court_model_path = os.path.join(base_dir, "models", "keypoints_model.pth")
    court_line_detector = CourtLineDetector(court_model_path)
    court_keypoints = court_line_detector.predict(video_frames[0])

    # 選出左右兩個玩家
    player_detections = player_tracker.choose_and_filter_players(court_keypoints, player_detections)
    player_frames_payload = serialize_player_frames(player_detections)

    # ===== 3. Ball Detection =====
    print("執行 Ball Detection（使用你的專屬網球模型）...")
    ball_model_path = os.path.join(base_dir, "models", "best_ball_detect_model.pt")

    ball_tracker = BallTracker(
        model_path=ball_model_path,   # ← 你的王牌模型
        conf=0.15              # 可以比官方再低一點，因為你的模型超專精
    )

    # （A）逐幀偵測球
    raw_ball_detections, detection_mask = ball_tracker.detect_frames(
        video_frames, 
        read_from_stub=False,
        stub_path=os.path.join(base_dir, "ball_detections.pkl")
    )

    # （B）插值補缺失 + 平滑
    smooth_ball_positions = ball_tracker.interpolate_ball_positions(raw_ball_detections)

    # （C）輸出 JSON（依 video_info.json 格式）
    json_output_path = os.path.join(base_dir, "data", "video_info_generated.json")
    save_video_info_json(
        output_path=json_output_path,
        video_name=os.path.basename(input_path),
        fps=fps,
        player_frames=player_frames_payload,
        detected_balls=raw_ball_detections,
        interpolated_balls=smooth_ball_positions,
        detection_mask=detection_mask,
    )
    print(f"球員/球位置 JSON 已輸出至: {json_output_path}")

    # ===== 4. 球場同質變換 + 世界座標 =====
    print("計算球場同質變換與世界座標...")
    H_img_to_world, _ = compute_homography(court_keypoints)
    player_world_positions = project_player_positions(H_img_to_world, player_detections)
    ball_world_positions = project_ball_positions(H_img_to_world, smooth_ball_positions)

    world_frames = build_world_frames(
        fps=fps,
        player_frames_image=player_detections,
        player_frames_world=player_world_positions,
        player_serialized=player_frames_payload,
        ball_frames_image=smooth_ball_positions,
        ball_frames_world=ball_world_positions,
        detection_mask=detection_mask,
    )

    world_json_path = os.path.join(base_dir, "data", "world_coordinate_info.json")
    save_world_coordinate_json(
        output_path=world_json_path,
        video_name=os.path.basename(input_path),
        fps=fps,
        frames=world_frames,
        homography_matrix=H_img_to_world,
    )
    print(f"世界座標 JSON 已輸出至: {world_json_path}")

    print("計算球速並寫回 JSON...")
    update_ball_speed(
        world_json_path=world_json_path,
        video_json_path=json_output_path,
        smoothing_window=5,
    )
    print("球速欄位更新完成")

    print("偵測擊球事件 (racket contact)...")
    contact_events = detect_racket_contacts(
        world_json_path=world_json_path,
        video_json_path=json_output_path,
    )
    print(f"擊球事件數量: {len(contact_events)}")

    print("偵測球彈跳事件 (bounce)...")
    bounce_events = detect_bounces(
        world_json_path=world_json_path,
        video_json_path=json_output_path,
        contact_events=contact_events,
    )
    print(f"彈跳事件數量: {len(bounce_events)}")

    minicourt_dir = os.path.join(base_dir, "videos", "output_minicourt")
    os.makedirs(minicourt_dir, exist_ok=True)
    minicourt_video_path = os.path.join(minicourt_dir, "minicourt_output_video1.mp4")
    render_minicourt_video(world_frames, minicourt_video_path, fps)
    print(f"Mini court 驗證影片輸出至: {minicourt_video_path}")

    # ===== 5. 合成畫面 =====
    print("繪製輸出影片內容...")

    # 玩家框框
    output_frames = player_tracker.draw_bboxes(video_frames, player_detections)

    # 球框框
    output_frames = ball_tracker.draw_bboxes(output_frames, smooth_ball_positions, detection_mask)

    # 球場線段
    output_frames = court_line_detector.draw_keypoints_on_video(output_frames, court_keypoints)

    # ===== 6. 輸出影片 =====
    print(f"輸出影片中: {output_path}")
    save_video(output_frames, output_path, fps=fps)
    print(f"輸出影片已儲存至: {output_path}")


if __name__ == "__main__":
    main()
