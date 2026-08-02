"""
Анализ лица через MediaPipe Face Mesh: моргания, направление взгляда,
повороты/наклоны головы, прикосновения рук к лицу.
"""
import cv2
import numpy as np
import mediapipe as mp

mp_face_mesh = mp.solutions.face_mesh
mp_hands = mp.solutions.hands

# Индексы ключевых точек в MediaPipe Face Mesh (468 точек)
LEFT_EYE = [33, 160, 158, 133, 153, 144]
RIGHT_EYE = [362, 385, 387, 263, 373, 380]
LEFT_IRIS = [468, 469, 470, 471]
RIGHT_IRIS = [473, 474, 475, 476]
NOSE_TIP = 1
CHIN = 152
LEFT_EAR = 234
RIGHT_EAR = 454
FOREHEAD = 10


def _eye_aspect_ratio(landmarks, eye_points, w, h):
    pts = np.array([(landmarks[i].x * w, landmarks[i].y * h) for i in eye_points])
    vertical1 = np.linalg.norm(pts[1] - pts[5])
    vertical2 = np.linalg.norm(pts[2] - pts[4])
    horizontal = np.linalg.norm(pts[0] - pts[3])
    if horizontal == 0:
        return 0
    return (vertical1 + vertical2) / (2.0 * horizontal)


def analyze_face(video_path: str, max_frames: int = 300) -> dict:
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25

    blink_count = 0
    was_closed = False
    ear_threshold = 0.21

    gaze_offsets = []
    head_yaw_changes = []
    head_pitch_changes = []
    hand_face_touches = 0

    prev_yaw = None
    frame_idx = 0
    face_frames = 0
    hand_frames_near_face = 0

    with mp_face_mesh.FaceMesh(
        max_num_faces=1, refine_landmarks=True,
        min_detection_confidence=0.5, min_tracking_confidence=0.5
    ) as face_mesh, mp_hands.Hands(
        max_num_hands=2, min_detection_confidence=0.5, min_tracking_confidence=0.5
    ) as hands:

        while cap.isOpened() and frame_idx < max_frames:
            ret, frame = cap.read()
            if not ret:
                break
            frame_idx += 1

            h, w = frame.shape[:2]
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            face_result = face_mesh.process(rgb)
            hand_result = hands.process(rgb)

            if face_result.multi_face_landmarks:
                face_frames += 1
                lm = face_result.multi_face_landmarks[0].landmark

                # --- Моргания ---
                left_ear = _eye_aspect_ratio(lm, LEFT_EYE, w, h)
                right_ear = _eye_aspect_ratio(lm, RIGHT_EYE, w, h)
                avg_ear = (left_ear + right_ear) / 2.0

                if avg_ear < ear_threshold:
                    was_closed = True
                else:
                    if was_closed:
                        blink_count += 1
                    was_closed = False

                # --- Направление взгляда (смещение зрачка относительно центра глаза) ---
                try:
                    left_iris = np.mean([(lm[i].x, lm[i].y) for i in LEFT_IRIS], axis=0)
                    left_eye_center = np.mean([(lm[i].x, lm[i].y) for i in LEFT_EYE], axis=0)
                    offset = np.linalg.norm(left_iris - left_eye_center)
                    gaze_offsets.append(offset)
                except (IndexError, KeyError):
                    pass

                # --- Поворот головы (yaw через нос/уши) ---
                nose = np.array([lm[NOSE_TIP].x, lm[NOSE_TIP].y])
                left_ear_pt = np.array([lm[LEFT_EAR].x, lm[LEFT_EAR].y])
                right_ear_pt = np.array([lm[RIGHT_EAR].x, lm[RIGHT_EAR].y])
                face_width = np.linalg.norm(left_ear_pt - right_ear_pt) + 1e-6
                yaw = (nose[0] - (left_ear_pt[0] + right_ear_pt[0]) / 2) / face_width

                if prev_yaw is not None:
                    head_yaw_changes.append(abs(yaw - prev_yaw))
                prev_yaw = yaw

                # --- Рука около лица ---
                if hand_result.multi_hand_landmarks:
                    face_center = np.array([lm[NOSE_TIP].x, lm[NOSE_TIP].y])
                    for hand_lm in hand_result.multi_hand_landmarks:
                        wrist = hand_lm.landmark[0]
                        hand_pt = np.array([wrist.x, wrist.y])
                        dist = np.linalg.norm(hand_pt - face_center)
                        if dist < 0.15:
                            hand_frames_near_face += 1
                            break

    cap.release()

    duration_sec = frame_idx / fps if fps else 0
    blink_rate = (blink_count / duration_sec * 60) if duration_sec > 0 else 0  # морганий в минуту

    gaze_instability = float(np.std(gaze_offsets)) if gaze_offsets else 0.0
    head_movement = float(np.mean(head_yaw_changes)) if head_yaw_changes else 0.0
    hand_touch_ratio = (hand_frames_near_face / face_frames) if face_frames else 0.0

    return {
        "frames_analyzed": frame_idx,
        "face_detected_ratio": (face_frames / frame_idx) if frame_idx else 0,
        "blink_count": blink_count,
        "blink_rate_per_min": blink_rate,
        "gaze_instability": gaze_instability,
        "head_movement": head_movement,
        "hand_touch_ratio": hand_touch_ratio,
    }
