import tensorflow as tf
import numpy as np
from tensorflow.keras.preprocessing import image # type: ignore
import tempfile
import os

# Path to your trained model
MODEL_PATH = os.path.join(os.path.dirname(__file__), "cnn_model_ALL.keras")

# Load the model once at server startup
print("🚀 Loading Diabetic Retinopathy Model...")
model = tf.keras.models.load_model(MODEL_PATH)
print("✅ Model loaded successfully from:", MODEL_PATH)

# Define label order (based on your training dataset)
CLASS_NAMES = ["no_dr", "mild", "moderate", "severe", "proliferative"]

def preprocess_image(img_path):
    """Prepares image for model prediction."""
    img = image.load_img(img_path, target_size=(224, 224))  # Update if your model used a different input size
    img_array = image.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0)
    img_array = img_array / 255.0
    return img_array

def predict(img_input):
    """
    Predicts DR stage and returns (predicted_label, confidence_score).
    Accepts Django UploadedFile, file path, or bytes.
    """
    # Case 1: File object (from upload)
    if hasattr(img_input, 'temporary_file_path'):
        img_path = img_input.temporary_file_path()

    # Case 2: In-memory image (from AJAX upload)
    elif hasattr(img_input, 'read'):
        with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as temp:
            temp.write(img_input.read())
            img_path = temp.name

    # Case 3: Base64-decoded or direct file path
    elif isinstance(img_input, (bytes, bytearray, str)):
        if isinstance(img_input, str) and os.path.exists(img_input):
            img_path = img_input  # direct path
        else:
            with tempfile.NamedTemporaryFile(delete=False, suffix='.png') as temp:
                temp.write(img_input if isinstance(img_input, bytes) else img_input.encode())
                img_path = temp.name
    else:
        raise ValueError("Unsupported image input type")

    # Preprocess and predict
    img_array = preprocess_image(img_path)
    predictions = model.predict(img_array)
    predicted_index = np.argmax(predictions)
    predicted_label = CLASS_NAMES[predicted_index]
    confidence = float(np.max(predictions))

    # Clean temp file if created
    if os.path.exists(img_path) and "tmp" in img_path:
        os.remove(img_path)

    return predicted_label, confidence
