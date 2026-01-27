"""Check video FPS."""
import cv2
import os

video_dir = "videos/input_videos"
for fname in os.listdir(video_dir):
    if fname.endswith(".mp4"):
        path = os.path.join(video_dir, fname)
        cap = cv2.VideoCapture(path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.release()
        print(f"{fname}: FPS={fps}, Frames={frames}")
