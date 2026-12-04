import os


model_save_directory = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
model_save_file = "mnist_trained.keras"


if not os.path.exists(model_save_directory):
    os.makedirs(model_save_directory)