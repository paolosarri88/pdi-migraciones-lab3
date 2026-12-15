"""Comparación facial local entre la foto del tótem y el rostro impreso en la cédula.

Usa los modelos abiertos de OpenCV Zoo: YuNet detecta el rostro y SFace calcula sus rasgos.
Las imágenes no salen del servidor. SFace considera la misma persona desde 0,363 de similitud
coseno (umbral publicado con el modelo); toleran barba, peinado o lentes, no otra cara.
"""
import functools
from pathlib import Path

MODELS = Path(__file__).parent / 'models'
DETECTOR = MODELS / 'face_detection_yunet_2023mar.onnx'
RECOGNIZER = MODELS / 'face_recognition_sface_2021dec.onnx'
THRESHOLD = 0.363


@functools.lru_cache(maxsize=1)
def _models():
    import cv2
    if not DETECTOR.exists() or not RECOGNIZER.exists():
        raise FileNotFoundError('Modelos faciales no instalados.')
    detector = cv2.FaceDetectorYN.create(str(DETECTOR), '', (320, 320), 0.6, 0.3, 5000)
    return cv2, detector, cv2.FaceRecognizerSF.create(str(RECOGNIZER), '')


def _image(raw, mime):
    cv2, _, _ = _models()
    import numpy as np
    if mime == 'application/pdf':
        import pymupdf
        document = pymupdf.open(stream=raw)
        raw = document[0].get_pixmap(matrix=pymupdf.Matrix(3, 3)).tobytes('png')
        document.close()
    return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)


def _feature(image):
    cv2, detector, recognizer = _models()
    if image is None:
        return None
    height, width = image.shape[:2]
    scale = min(1.0, 1600 / max(height, width))
    if scale < 1:
        image = cv2.resize(image, (int(width * scale), int(height * scale)))
        height, width = image.shape[:2]
    detector.setInputSize((width, height))
    _, faces = detector.detect(image)
    if faces is None or not len(faces):
        return None
    # La cédula chilena trae una foto pequeña de seguridad: se usa el rostro más grande.
    largest = max(faces, key=lambda face: face[2] * face[3])
    return recognizer.feature(recognizer.alignCrop(image, largest))


def compare(face_raw, face_mime, document_raw, document_mime):
    """Devuelve status: match, mismatch, no_face, no_document_face o unavailable."""
    try:
        cv2, _, recognizer = _models()
        live = _feature(_image(face_raw, face_mime))
        if live is None:
            return {'status': 'no_face'}
        printed = _feature(_image(document_raw, document_mime))
        if printed is None:
            return {'status': 'no_document_face'}
        score = float(recognizer.match(live, printed, cv2.FaceRecognizerSF_FR_COSINE))
        return {'status': 'match' if score >= THRESHOLD else 'mismatch', 'score': round(score, 3), 'threshold': THRESHOLD}
    except Exception:
        return {'status': 'unavailable'}
