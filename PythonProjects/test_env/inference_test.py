import tensorflow as tf
import matplotlib.pyplot as plt
import numpy as np

# Load the saved model
model = tf.keras.models.load_model('cifar10_model.keras')

# Remove the softmax layer if already included, or add it for probability outputs
# The saved model has a Dense(10) output with from_logits=True training, so we add softmax
probability_model = tf.keras.Sequential([model, tf.keras.layers.Softmax()])

# Load CIFAR-10 test dataset for inference
from tensorflow.keras import datasets
(train_images, train_labels), (test_images, test_labels) = datasets.cifar10.load_data()

# Normalize pixel values
test_images = test_images / 255.0

class_names = ['airplane', 'automobile', 'bird', 'cat', 'deer',
               'dog', 'frog', 'horse', 'ship', 'truck']

# Perform inference on test images
predictions = probability_model.predict(test_images)
predicted_labels = np.argmax(predictions, axis=1)

# Create a figure with one image per class
plt.figure(figsize=(10, 10))
for i in range(10):
    # Find the first test image with this class label
    idx = np.where(test_labels[:] == i)[0][0]
    
    plt.subplot(5, 5, i+1)
    plt.xticks([])
    plt.yticks([])
    plt.grid(False)
    plt.imshow(test_images[idx])
    
    predicted_class = class_names[predicted_labels[idx]]
    true_class = class_names[test_labels[idx][0]]
    confidence = np.max(predictions[idx])
    
    # Green if correct, red if wrong
    color = 'green' if predicted_labels[idx] == test_labels[idx][0] else 'red'
    
    plt.xlabel(f"Pred: {predicted_class} ({confidence:.2f})\nTrue: {true_class}", 
               color=color, fontsize=10)

plt.tight_layout()
plt.show()