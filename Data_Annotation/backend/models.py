import torch
from ultralytics import YOLO
from PIL import Image

class AnnotationModel:
    def __init__(self, model_name='yolov8m.pt'):
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.model = YOLO(model_name)
        self.model.to(self.device)
        
        self.coco_classes = {
            0: 'person', 1: 'bicycle', 2: 'car', 3: 'motorcycle', 4: 'airplane',
            5: 'bus', 6: 'train', 7: 'truck', 8: 'boat', 9: 'traffic light',
            10: 'fire hydrant', 11: 'stop sign', 12: 'parking meter', 13: 'bench',
            14: 'cat', 15: 'dog', 16: 'horse', 17: 'sheep', 18: 'cow', 19: 'elephant',
            20: 'bear', 21: 'zebra', 22: 'giraffe', 23: 'backpack', 24: 'umbrella',
            25: 'handbag', 26: 'tie', 27: 'suitcase', 28: 'frisbee', 29: 'skis',
            30: 'snowboard', 31: 'sports ball', 32: 'kite', 33: 'baseball bat',
            34: 'baseball glove', 35: 'skateboard', 36: 'surfboard', 37: 'tennis racket',
            38: 'bottle', 39: 'wine glass', 40: 'cup', 41: 'fork', 42: 'knife',
            43: 'spoon', 44: 'bowl', 45: 'banana', 46: 'apple', 47: 'sandwich',
            48: 'orange', 49: 'broccoli', 50: 'carrot', 51: 'hot dog', 52: 'pizza',
            53: 'donut', 54: 'cake', 55: 'chair', 56: 'couch', 57: 'potted plant',
            58: 'bed', 59: 'dining table', 60: 'toilet', 61: 'tv', 62: 'laptop',
            63: 'mouse', 64: 'remote', 65: 'keyboard', 66: 'microwave', 67: 'oven',
            68: 'toaster', 69: 'sink', 70: 'refrigerator', 71: 'book', 72: 'clock',
            73: 'vase', 74: 'scissors', 75: 'teddy bear', 76: 'hair drier', 77: 'toothbrush'
        }
    
    def detect_objects(self, image_path):
        """Detect objects in image"""
        image = Image.open(image_path)
        results = self.model(image)
        
        detections = []
        for result in results:
            for box in result.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist()
                conf = float(box.conf[0])
                class_id = int(box.cls[0])
                class_name = self.coco_classes.get(class_id, 'unknown')
                
                detections.append({
                    'bbox': [x1, y1, x2, y2],
                    'confidence': conf,
                    'class_id': class_id,
                    'class_name': class_name
                })
        
        return {
            'detections': detections,
            'num_objects': len(detections),
            'width': image.width,
            'height': image.height
        }
    
    def get_available_classes(self):
        return list(self.coco_classes.values())

class ModelFactory:
    _model = None
    
    @staticmethod
    def get_annotation_model(model_name='yolov8m.pt', threshold=0.5):
        if ModelFactory._model is None:
            ModelFactory._model = AnnotationModel(model_name)
        return ModelFactory._model
    
    @staticmethod
    def get_description_generator(api_key=''):
        return None

class DescriptionGenerator:
    pass