"""
Transcription Service
Uses OpenAI Whisper for audio transcription
"""

import os
import subprocess
import tempfile
from typing import Dict, Any, Optional


class TranscriptionService:
    """Audio transcription using Whisper"""
    
    def __init__(self, model_name: str = 'base'):
        """
        Initialize transcription service
        
        Args:
            model_name: Whisper model to use (tiny, base, small, medium, large)
        """
        self.model_name = model_name
        self.model = None
        self._whisper_available = None
    
    def is_available(self) -> bool:
        """Check if Whisper is available"""
        if self._whisper_available is not None:
            return self._whisper_available
        
        try:
            import whisper
            self._whisper_available = True
        except ImportError:
            self._whisper_available = False
        
        return self._whisper_available
    
    def _load_model(self):
        """Load Whisper model if not already loaded"""
        if self.model is None:
            import whisper
            self.model = whisper.load_model(self.model_name)
    
    def transcribe(self, audio_path: str) -> Dict[str, Any]:
        """
        Transcribe audio file
        
        Args:
            audio_path: Path to audio file
            
        Returns:
            Dictionary with transcription text and metadata
        """
        if not self.is_available():
            return {
                'text': '',
                'error': 'Whisper not available. Please install with: pip install openai-whisper',
                'language': 'unknown',
                'duration': 0
            }
        
        try:
            # Convert webm to wav if needed
            if audio_path.endswith('.webm'):
                audio_path = self._convert_to_wav(audio_path)
            
            # Load model
            self._load_model()
            
            # Transcribe
            result = self.model.transcribe(
                audio_path,
                fp16=False,  # Use FP32 for better compatibility
                language=None,  # Auto-detect language
                task='transcribe'
            )
            
            return {
                'text': result['text'].strip(),
                'language': result.get('language', 'en'),
                'segments': result.get('segments', []),
                'duration': self._get_duration(result.get('segments', []))
            }
            
        except Exception as e:
            return {
                'text': '',
                'error': str(e),
                'language': 'unknown',
                'duration': 0
            }
    
    def _convert_to_wav(self, webm_path: str) -> str:
        """Convert webm audio to wav format using ffmpeg"""
        try:
            wav_path = webm_path.replace('.webm', '.wav')
            
            # Use ffmpeg for conversion
            subprocess.run([
                'ffmpeg', '-i', webm_path,
                '-ar', '16000',  # 16kHz sample rate
                '-ac', '1',      # Mono
                '-y',            # Overwrite
                wav_path
            ], check=True, capture_output=True)
            
            return wav_path
            
        except subprocess.CalledProcessError:
            # If ffmpeg fails, try to use the file directly
            return webm_path
        except FileNotFoundError:
            # ffmpeg not installed
            return webm_path
    
    def _get_duration(self, segments: list) -> float:
        """Calculate total duration from segments"""
        if not segments:
            return 0
        return segments[-1].get('end', 0)
    
    def transcribe_with_timestamps(self, audio_path: str) -> Dict[str, Any]:
        """
        Transcribe with word-level timestamps
        
        Args:
            audio_path: Path to audio file
            
        Returns:
            Dictionary with transcription and timestamps
        """
        if not self.is_available():
            return {'text': '', 'error': 'Whisper not available'}
        
        try:
            self._load_model()
            
            result = self.model.transcribe(
                audio_path,
                fp16=False,
                word_timestamps=True
            )
            
            # Extract word-level timestamps
            words_with_timestamps = []
            for segment in result.get('segments', []):
                for word in segment.get('words', []):
                    words_with_timestamps.append({
                        'word': word['word'],
                        'start': word['start'],
                        'end': word['end']
                    })
            
            return {
                'text': result['text'].strip(),
                'language': result.get('language', 'en'),
                'words': words_with_timestamps,
                'segments': result.get('segments', [])
            }
            
        except Exception as e:
            return {'text': '', 'error': str(e)}


class FallbackTranscriptionService:
    """
    Fallback transcription service using external APIs
    when local Whisper is not available
    """
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key
    
    def transcribe(self, audio_path: str) -> Dict[str, Any]:
        """
        Transcribe using OpenAI API
        
        This requires an OpenAI API key and sends audio to their servers
        """
        if not self.api_key:
            return {
                'text': '',
                'error': 'API key not configured for fallback transcription',
                'language': 'unknown'
            }
        
        try:
            import requests
            
            with open(audio_path, 'rb') as audio_file:
                response = requests.post(
                    'https://api.openai.com/v1/audio/transcriptions',
                    headers={'Authorization': f'Bearer {self.api_key}'},
                    files={'file': audio_file},
                    data={'model': 'whisper-1'}
                )
            
            if response.status_code == 200:
                result = response.json()
                return {
                    'text': result.get('text', ''),
                    'language': 'en',  # API doesn't return language
                    'duration': 0
                }
            else:
                return {
                    'text': '',
                    'error': f'API error: {response.status_code}',
                    'language': 'unknown'
                }
                
        except Exception as e:
            return {
                'text': '',
                'error': str(e),
                'language': 'unknown'
            }


# For testing
if __name__ == '__main__':
    service = TranscriptionService()
    
    print(f"Whisper available: {service.is_available()}")
    
    if service.is_available():
        # Test with a sample audio file
        test_path = "test_audio.wav"
        if os.path.exists(test_path):
            result = service.transcribe(test_path)
            print(f"Transcription: {result['text']}")
            print(f"Language: {result['language']}")
