import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator # type: ignore
import os

# Path to your model
MODEL_PATH = os.path.join("detection", "cnn_model_ALL.keras")

# Load the model
print("🚀 Loading model...")
model = tf.keras.models.load_model(MODEL_PATH)
print("✅ Model loaded successfully")

# Path to your test dataset folder (update this path)
# Your dataset should have subfolders like: test/no_dr/, test/mild/, etc.
TEST_DATA_DIR = os.path.join("dataset", "test")

# Image preprocessing (same as during training)
datagen = ImageDataGenerator(rescale=1.0/255.0)

test_generator = datagen.flow_from_directory(
    TEST_DATA_DIR,
    target_size=(224, 224),   # must match your training input size
    batch_size=16,
    class_mode='categorical',
    shuffle=False
)

# Evaluate accuracy
print("📊 Evaluating model...")
loss, accuracy = model.evaluate(test_generator, verbose=1)
print(f"✅ Test Accuracy: {accuracy * 100:.2f}%")
print(f"📉 Test Loss: {loss:.4f}")
