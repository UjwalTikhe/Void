#!/bin/bash
# Script to build the custom DataMentor AI Ollama model

echo "Building DataMentor AI custom model..."
echo "This will download Llama 3.1 8B and customize it for data analytics"
echo ""

# Check if Ollama is installed
if ! command -v ollama &> /dev/null; then
    echo "Error: Ollama is not installed or not in PATH"
    echo "Please install Ollama from https://ollama.ai"
    exit 1
fi

# Check if Ollama is running
if ! ollama list &> /dev/null; then
    echo "Starting Ollama server..."
    ollama serve &
    sleep 5
fi

# Build the custom model
echo "Building custom model from Modelfile..."
ollama create datamentor-ai -f Modelfile

if [ $? -eq 0 ]; then
    echo ""
    echo "✓ DataMentor AI model built successfully!"
    echo ""
    echo "To use the new model, update your .env file:"
    echo "OLLAMA_MODEL=datamentor-ai"
    echo ""
    echo "Test the model:"
    echo "ollama run datamentor-ai"
else
    echo ""
    echo "✗ Model build failed. Please check the error messages above."
    exit 1
fi
