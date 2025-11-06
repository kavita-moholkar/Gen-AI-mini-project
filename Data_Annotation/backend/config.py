import os

class Config:
    # Base directory
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    
    # File paths
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'data', 'uploads')
    ANNOTATIONS_FOLDER = os.path.join(BASE_DIR, 'data', 'annotations')
    
    # Create folders
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(ANNOTATIONS_FOLDER, exist_ok=True)
    
    # Upload settings
    MAX_UPLOAD_SIZE = 50 * 1024 * 1024
    SUPPORTED_IMAGE_FORMATS = ['jpg', 'jpeg', 'png', 'bmp', 'webp']
    SUPPORTED_FORMATS = ['YOLO', 'COCO']
    
    # Model settings
    YOLO_MODEL = 'yolov8m.pt'
    CONFIDENCE_THRESHOLD = 0.5
    DEBUG = False
    
    # Google Gemini API
    GEMINI_API_KEY = "AIzaSyCi-zd_leyyJltlQRvHR20Q0AbTO-JsLnE" 

config = Config()