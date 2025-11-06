import json
import os

class YOLOAnnotationExporter:
    @staticmethod
    def export(detections, image_width, image_height, output_path, classes):
        """Export detections in YOLO format (normalized coordinates)"""
        with open(output_path, 'w') as f:
            for detection in detections:
                x1, y1, x2, y2 = detection['bbox']
                
                # Normalize coordinates
                center_x = ((x1 + x2) / 2) / image_width
                center_y = ((y1 + y2) / 2) / image_height
                width = (x2 - x1) / image_width
                height = (y2 - y1) / image_height
                
                # Write: class_id center_x center_y width height
                f.write(f"{detection['class_id']} {center_x:.6f} {center_y:.6f} {width:.6f} {height:.6f}\n")

class COCOAnnotationExporter:
    @staticmethod
    def export(image_id, detections, image_width, image_height, classes):
        """Export detections in COCO format"""
        annotations = []
        for i, detection in enumerate(detections):
            x1, y1, x2, y2 = detection['bbox']
            bbox = [x1, y1, x2 - x1, y2 - y1]
            area = (x2 - x1) * (y2 - y1)
            
            annotation = {
                'id': i + 1,
                'image_id': image_id,
                'category_id': detection['class_id'],
                'bbox': bbox,
                'area': area,
                'iscrowd': 0,
                'confidence': detection['confidence']
            }
            annotations.append(annotation)
        
        return annotations

class DatasetManager:
    @staticmethod
    def create_class_names_file(classes, output_path):
        """Create obj.names file"""
        with open(output_path, 'w') as f:
            for cls in classes:
                f.write(f"{cls}\n")
    
    @staticmethod
    def get_image_metadata(image_path):
        """Get image metadata"""
        from PIL import Image
        img = Image.open(image_path)
        return {
            'width': img.width,
            'height': img.height,
            'format': img.format,
            'size': os.path.getsize(image_path)
        }
