import google.generativeai as genai
from PIL import Image

class GeminiAIService:
    def __init__(self, api_key):
        """Initialize Gemini AI service"""
        self.api_key = api_key
        if api_key:
            genai.configure(api_key=api_key)
            try:
                self.model = genai.GenerativeModel('gemini-2.0-flash')
            except:
                try:
                    self.model = genai.GenerativeModel('gemini-1.5-pro')
                except:
                    self.model = genai.GenerativeModel('gemini-pro')
        else:
            self.model = None
    
    def is_available(self):
        """Check if Gemini is configured"""
        return self.model is not None
    
    def generate_image_description(self, image_path):
        """Generate detailed description of image"""
        if not self.is_available():
            return "Gemini API not configured"
        
        try:
            image = Image.open(image_path)
            
            prompt = """Analyze this image and provide:
1. Scene description (1-2 sentences)
2. Main objects detected
3. Scene context
4. Lighting and image quality
5. Best use case for ML training

Keep it concise."""
            
            response = self.model.generate_content([image, prompt])
            return response.text
        
        except Exception as e:
            return f"Error: {str(e)}"
    
    def validate_detections(self, image_path, detections):
        """Validate if detected objects match image content"""
        if not self.is_available():
            return "Gemini API not configured"
        
        try:
            image = Image.open(image_path)
            
            detected_list = "\n".join([
                f"- {d['class_name']} (confidence: {d['confidence']:.2%})"
                for d in detections
            ])
            
            prompt = f"""I detected these objects in the image:
{detected_list}

Please validate these detections and provide your response in the following format:

1. Are these detections reasonable? (Yes/No): [Your answer]
2. Any obvious missed objects?: [Your answer]
3. Any false positives?: [Your answer]  
4. Improvement suggestions?: [Your answer]

Make sure to include the questions in your response and be concise in your answers."""
            
            response = self.model.generate_content([image, prompt])
            
            # Ensure the response includes the questions if the AI didn't include them
            response_text = response.text
            if not any(question in response_text for question in ["Are these detections reasonable?", "Any obvious missed objects?", "Any false positives?", "Improvement suggestions?"]):
                # If questions are missing, format the response properly
                lines = [line.strip() for line in response_text.strip().split('\n') if line.strip()]
                formatted_response = "VALIDATION RESULTS:\n\n"
                formatted_response += "1. Are these detections reasonable? (Yes/No): " + (lines[0] if len(lines) > 0 else "No response") + "\n"
                formatted_response += "2. Any obvious missed objects?: " + (lines[1] if len(lines) > 1 else "No response") + "\n"
                formatted_response += "3. Any false positives?: " + (lines[2] if len(lines) > 2 else "No response") + "\n"
                formatted_response += "4. Improvement suggestions?: " + (lines[3] if len(lines) > 3 else "No response")
                return formatted_response
            
            return response_text
        
        except Exception as e:
            return f"Error: {str(e)}"
    
    def suggest_annotations(self, image_path):
        """Suggest improved annotations"""
        if not self.is_available():
            return "Gemini API not configured"
        
        try:
            image = Image.open(image_path)
            
            prompt = """Suggest comprehensive annotations for this image:

1. Scene type/category
2. Main subjects with detailed descriptions
3. Important contextual information
4. Recommended labels for training datasets
5. Potential applications/use cases
6. Data quality assessment

Be specific and practical."""
            
            response = self.model.generate_content([image, prompt])
            return response.text
        
        except Exception as e:
            return f"Error: {str(e)}"

gemini_service = None

def init_gemini(api_key):
    """Initialize Gemini service"""
    global gemini_service
    gemini_service = GeminiAIService(api_key)
    return gemini_service

def get_gemini_service():
    """Get Gemini service instance"""
    global gemini_service
    if gemini_service is None:
        from config import Config
        gemini_service = GeminiAIService(Config.GEMINI_API_KEY)
    return gemini_service
