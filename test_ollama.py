import requests
import json

def test_ollama():
    try:
        response = requests.post(
            'http://localhost:11434/api/generate',
            json={
                'model': 'llama3',
                'prompt': 'Write a test sentence.',
                'max_tokens': 100,
                'temperature': 0.7,
                'stream': False  # Disable streaming for simpler response handling
            }
        )
        
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"Generated text: {result.get('response', 'No response')}")
        else:
            print(f"Error: {response.text}")
            
    except Exception as e:
        print(f"Error: {str(e)}")

if __name__ == "__main__":
    test_ollama() 