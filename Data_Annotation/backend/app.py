from flask import Flask, request, jsonify
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
import json
import shutil
from datetime import datetime
from gemini_service import init_gemini, get_gemini_service
from config import Config
from models import ModelFactory, AnnotationModel
from utils import YOLOAnnotationExporter, COCOAnnotationExporter, DatasetManager

# Initialize Flask
app = Flask(__name__)
app.config.from_object(Config)
CORS(app)

# Initialize models
annotation_model = None

def init_models():
    global annotation_model
    annotation_model = ModelFactory.get_annotation_model(
        Config.YOLO_MODEL,
        Config.CONFIDENCE_THRESHOLD
    )

@app.before_request
def startup():
    global annotation_model
    if annotation_model is None:
        init_models()

# ============== FRONTEND ROUTES ==============

@app.route('/', methods=['GET'])
def index():
    """Serve frontend HTML"""
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(backend_dir)
    frontend_path = os.path.join(project_root, 'frontend', 'index.html')
    with open(frontend_path, 'r', encoding='utf-8') as f:
        return f.read()

@app.route('/style.css', methods=['GET'])
def serve_css():
    """Serve CSS file"""
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(backend_dir)
    frontend_path = os.path.join(project_root, 'frontend', 'style.css')
    with open(frontend_path, 'r', encoding='utf-8') as f:
        return f.read(), 200, {'Content-Type': 'text/css'}

@app.route('/script.js', methods=['GET'])
def serve_js():
    """Serve JavaScript file"""
    backend_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(backend_dir)
    frontend_path = os.path.join(project_root, 'frontend', 'script.js')
    with open(frontend_path, 'r', encoding='utf-8') as f:
        return f.read(), 200, {'Content-Type': 'application/javascript'}

# ============== API ENDPOINTS ==============

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check"""
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()}), 200

@app.route('/api/upload', methods=['POST'])
def upload_image():
    """Upload and process image"""
    
    # Ensure folders exist
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(Config.ANNOTATIONS_FOLDER, exist_ok=True)
    
    # Validate
    if 'image' not in request.files:
        return jsonify({'error': 'No image provided'}), 400
    
    file = request.files['image']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    file_ext = file.filename.rsplit('.', 1)[-1].lower()
    if file_ext not in Config.SUPPORTED_IMAGE_FORMATS:
        return jsonify({'error': 'Unsupported format'}), 400
    
    # Save file
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
    filename = timestamp + filename
    file_path = os.path.join(Config.UPLOAD_FOLDER, filename)
    
    file.save(file_path)
    
    # Process image
    try:
        if annotation_model is None:
            init_models()
        
        result = annotation_model.detect_objects(file_path)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'path': file_path,
            'detections': result['detections'],
            'num_objects': result['num_objects'],
            'image_width': result['width'],
            'image_height': result['height'],
            'timestamp': datetime.now().isoformat()
        }), 200
    
    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)
        return jsonify({'error': str(e)}), 500

# ============== GENAI ENDPOINTS (GEMINI) ==============

@app.route('/api/genai/description/<filename>', methods=['GET'])
def get_image_description(filename):
    """Generate AI description for image"""
    try:
        gemini = get_gemini_service()
        
        if not gemini.is_available():
            return jsonify({
                'error': 'Gemini API not configured',
                'description': ''
            }), 400
        
        image_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        
        if not os.path.exists(image_path):
            return jsonify({'error': 'Image not found'}), 404
        
        description = gemini.generate_image_description(image_path)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'description': description
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/genai/validate/<filename>', methods=['POST'])
def validate_detections(filename):
    """Validate detections using Gemini"""
    try:
        gemini = get_gemini_service()
        
        if not gemini.is_available():
            return jsonify({
                'error': 'Gemini API not configured',
                'validation': ''
            }), 400
        
        data = request.get_json()
        detections = data.get('detections', [])
        
        image_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        
        if not os.path.exists(image_path):
            return jsonify({'error': 'Image not found'}), 404
        
        validation = gemini.validate_detections(image_path, detections)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'validation': validation
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/genai/suggestions/<filename>', methods=['GET'])
def get_annotations_suggestions(filename):
    """Get annotation suggestions from Gemini"""
    try:
        gemini = get_gemini_service()
        
        if not gemini.is_available():
            return jsonify({
                'error': 'Gemini API not configured',
                'suggestions': ''
            }), 400
        
        image_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        
        if not os.path.exists(image_path):
            return jsonify({'error': 'Image not found'}), 404
        
        suggestions = gemini.suggest_annotations(image_path)
        
        return jsonify({
            'success': True,
            'filename': filename,
            'suggestions': suggestions
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/export/<filename>', methods=['POST'])
def export_annotations(filename):
    """Export annotations to dataset"""
    
    # Ensure folders exist
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    os.makedirs(Config.ANNOTATIONS_FOLDER, exist_ok=True)
    
    data = request.get_json()
    export_format = data.get('format', 'COCO')
    detections = data.get('detections', [])
    image_width = data.get('image_width')
    image_height = data.get('image_height')
    dataset_name = data.get('dataset_name', '')
    
    print(f"\n{'='*60}")
    print(f"EXPORT REQUEST")
    print(f"{'='*60}")
    print(f"Filename: {filename}")
    print(f"Format: {export_format}")
    print(f"Dataset: {dataset_name}")
    print(f"Detections: {len(detections)}")
    print(f"{'='*60}\n")
    
    try:
        uploaded_image_path = os.path.join(Config.UPLOAD_FOLDER, filename)
        print(f"Image exists: {os.path.exists(uploaded_image_path)}")
        
        if export_format == 'COCO':
            coco_filename = filename.rsplit('.', 1)[0] + '_coco.json'
            
            if dataset_name:
                # Export to dataset folder
                dataset_dir = os.path.join(Config.ANNOTATIONS_FOLDER, dataset_name)
                annotations_dir = os.path.join(dataset_dir, 'annotations')
                images_dir = os.path.join(dataset_dir, 'images')
                
                print(f"Dataset mode - Creating folders...")
                os.makedirs(annotations_dir, exist_ok=True)
                os.makedirs(images_dir, exist_ok=True)
                
                coco_path = os.path.join(annotations_dir, coco_filename)
                image_dest_path = os.path.join(images_dir, filename)
                
                # Copy image to dataset
                if os.path.exists(uploaded_image_path):
                    shutil.copy2(uploaded_image_path, image_dest_path)
                    print(f"✓ Image copied to: {image_dest_path}")
                else:
                    print(f"✗ Source image not found: {uploaded_image_path}")
            else:
                # Export to main annotations folder
                coco_path = os.path.join(Config.ANNOTATIONS_FOLDER, coco_filename)
                print(f"Simple mode - saving to: {coco_path}")
            
            # Create COCO annotation
            coco_annotations = COCOAnnotationExporter.export(
                hash(filename) % 1000000,
                detections,
                image_width,
                image_height,
                annotation_model.get_available_classes()
            )
            
            # Write JSON file
            os.makedirs(os.path.dirname(coco_path), exist_ok=True)
            with open(coco_path, 'w') as f:
                json.dump({
                    'info': {
                        'description': 'Auto-annotated image',
                        'date_created': datetime.now().isoformat()
                    },
                    'annotations': coco_annotations,
                    'categories': [
                        {'id': idx, 'name': name}
                        for idx, name in enumerate(annotation_model.get_available_classes())
                    ]
                }, f, indent=4)
            
            print(f"✓ COCO JSON exported to: {coco_path}")
            print(f"{'='*60}\n")
            
            return jsonify({
                'success': True,
                'format': 'COCO',
                'filename': coco_filename,
                'path': coco_path
            }), 200
        
        elif export_format == 'YOLO':
            yolo_filename = filename.rsplit('.', 1)[0] + '.txt'
            
            if dataset_name:
                # Export to dataset folder
                dataset_dir = os.path.join(Config.ANNOTATIONS_FOLDER, dataset_name)
                labels_dir = os.path.join(dataset_dir, 'labels')
                images_dir = os.path.join(dataset_dir, 'images')
                
                print(f"Dataset mode - Creating folders...")
                os.makedirs(labels_dir, exist_ok=True)
                os.makedirs(images_dir, exist_ok=True)
                
                yolo_path = os.path.join(labels_dir, yolo_filename)
                image_dest_path = os.path.join(images_dir, filename)
                
                # Copy image to dataset
                if os.path.exists(uploaded_image_path):
                    shutil.copy2(uploaded_image_path, image_dest_path)
                    print(f"✓ Image copied to: {image_dest_path}")
                else:
                    print(f"✗ Source image not found: {uploaded_image_path}")
            else:
                # Export to main annotations folder
                yolo_path = os.path.join(Config.ANNOTATIONS_FOLDER, yolo_filename)
                print(f"Simple mode - saving to: {yolo_path}")
            
            # Create YOLO annotation
            os.makedirs(os.path.dirname(yolo_path), exist_ok=True)
            YOLOAnnotationExporter.export(
                detections,
                image_width,
                image_height,
                yolo_path,
                annotation_model.get_available_classes()
            )
            
            print(f"✓ YOLO TXT exported to: {yolo_path}")
            print(f"{'='*60}\n")
            
            return jsonify({
                'success': True,
                'format': 'YOLO',
                'filename': yolo_filename,
                'path': yolo_path
            }), 200
    
    except Exception as e:
        print(f"\n✗ Export error: {e}\n")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/dataset/create', methods=['POST'])
def create_dataset():
    """Create dataset"""
    
    os.makedirs(Config.ANNOTATIONS_FOLDER, exist_ok=True)
    
    data = request.get_json()
    dataset_name = data.get('name', 'dataset')
    
    try:
        dataset_dir = os.path.join(Config.ANNOTATIONS_FOLDER, dataset_name)
        os.makedirs(dataset_dir, exist_ok=True)
        os.makedirs(os.path.join(dataset_dir, 'images'), exist_ok=True)
        os.makedirs(os.path.join(dataset_dir, 'annotations'), exist_ok=True)
        
        # Create class names file
        DatasetManager.create_class_names_file(
            annotation_model.get_available_classes(),
            os.path.join(dataset_dir, 'obj.names')
        )
        
        return jsonify({
            'success': True,
            'dataset_name': dataset_name,
            'path': dataset_dir
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def get_stats():
    """Get stats"""
    uploaded_images = len(os.listdir(Config.UPLOAD_FOLDER)) if os.path.exists(Config.UPLOAD_FOLDER) else 0
    annotations = len(os.listdir(Config.ANNOTATIONS_FOLDER)) if os.path.exists(Config.ANNOTATIONS_FOLDER) else 0
    
    return jsonify({
        'uploaded_images': uploaded_images,
        'annotations': annotations,
        'device': 'GPU' if annotation_model and 'cuda' in str(annotation_model.device) else 'CPU'
    }), 200

if __name__ == '__main__':
    init_models()
    init_gemini(Config.GEMINI_API_KEY)
    
    print("\n" + "="*60)
    print("Automated Dataset Annotation Tool")
    print("="*60)
    print(f"Model: {Config.YOLO_MODEL}")
    print(f"Device: {'GPU 🚀' if annotation_model.device == 'cuda' else 'CPU'}")
    print(f"GenAI (Gemini): {'Enabled ✓' if Config.GEMINI_API_KEY else 'Disabled ✗'}")
    print(f"Frontend: http://127.0.0.1:5000")
    print("="*60 + "\n")
    app.run(debug=Config.DEBUG, host='0.0.0.0', port=5000)
