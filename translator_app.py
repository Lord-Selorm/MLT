import sys
import os
from PySide6.QtWidgets import (QApplication, QMainWindow, QVBoxLayout, QHBoxLayout,
                             QTextEdit, QPushButton, QComboBox, QLabel, QWidget,
                             QFileDialog, QSplitter, QStatusBar)
from PySide6.QtCore import Qt, QThread, Signal as pyqtSignal
from googletrans import Translator, LANGUAGES
from gtts import gTTS
import speech_recognition as sr
import tempfile
import time
import os
import pygame
from pygame import mixer

class SpeechToTextThread(QThread):
    finished = pyqtSignal(str)
    error = pyqtSignal(str)
    listening = pyqtSignal()
    recognizing = pyqtSignal()

    def run(self):
        try:
            recognizer = sr.Recognizer()
            with sr.Microphone() as source:
                self.listening.emit()
                # Adjust for ambient noise and set a higher timeout
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                try:
                    audio = recognizer.listen(source, timeout=8, phrase_time_limit=10)
                    self.recognizing.emit()
                    text = recognizer.recognize_google(audio)
                    self.finished.emit(text)
                except sr.WaitTimeoutError:
                    self.error.emit("No speech detected. Please try again.")
        except sr.UnknownValueError:
            self.error.emit("Could not understand audio. Please speak clearly.")
        except sr.RequestError as e:
            self.error.emit(f"Could not request results; {str(e)}")
        except Exception as e:
            self.error.emit(f"An error occurred: {str(e)}")

class TranslatorApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.translator = Translator()
        self.languages = LANGUAGES
        # Initialize pygame mixer in the main thread
        pygame.mixer.pre_init(44100, -16, 2, 2048)
        pygame.init()
        pygame.mixer.init()
        self.init_ui()
        self.setup_connections()
        
    def init_ui(self):
        self.setWindowTitle('Multi-Language Translator')
        self.setGeometry(100, 100, 900, 600)
        
        # Main widget and layout
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        
        # Language selection
        lang_layout = QHBoxLayout()
        
        # Source language
        self.src_lang_combo = QComboBox()
        self.src_lang_combo.addItem("Auto-detect", "auto")
        for code, name in self.languages.items():
            self.src_lang_combo.addItem(f"{name.title()} ({code})", code)
        
        # Swap button
        self.swap_btn = QPushButton("⇄")
        self.swap_btn.setFixedWidth(40)
        
        # Target language
        self.dest_lang_combo = QComboBox()
        for code, name in self.languages.items():
            self.dest_lang_combo.addItem(f"{name.title()} ({code})", code)
        # Set default target language to English
        self.dest_lang_combo.setCurrentText("English (en)")
        
        lang_layout.addWidget(QLabel("From:"))
        lang_layout.addWidget(self.src_lang_combo, 1)
        lang_layout.addWidget(self.swap_btn)
        lang_layout.addWidget(QLabel("To:"))
        lang_layout.addWidget(self.dest_lang_combo, 1)
        
        # Text areas
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Source text area
        self.src_text = QTextEdit()
        self.src_text.setPlaceholderText("Enter text to translate or use the microphone button...")
        
        # Target text area
        self.dest_text = QTextEdit()
        self.dest_text.setReadOnly(True)
        self.dest_text.setPlaceholderText("Translation will appear here...")
        
        splitter.addWidget(self.src_text)
        splitter.addWidget(self.dest_text)
        splitter.setSizes([400, 400])
        
        # Buttons
        btn_layout = QHBoxLayout()
        
        self.mic_btn = QPushButton("🎤")
        self.mic_btn.setToolTip("Speech to Text")
        self.mic_btn.setFixedWidth(50)
        
        self.translate_btn = QPushButton("Translate")
        self.translate_btn.setFixedWidth(100)
        
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setFixedWidth(100)
        
        self.speak_src_btn = QPushButton("🔊")
        self.speak_src_btn.setToolTip("Speak Source Text")
        self.speak_src_btn.setFixedWidth(50)
        
        self.speak_dest_btn = QPushButton("🔊")
        self.speak_dest_btn.setToolTip("Speak Translated Text")
        self.speak_dest_btn.setFixedWidth(50)
        
        btn_layout.addWidget(self.mic_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(self.speak_src_btn)
        btn_layout.addWidget(self.translate_btn)
        btn_layout.addWidget(self.clear_btn)
        btn_layout.addWidget(self.speak_dest_btn)
        
        # Add all to main layout
        main_layout.addLayout(lang_layout)
        main_layout.addWidget(splitter, 1)
        main_layout.addLayout(btn_layout)
        
        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        
        # Speech recognition thread
        self.speech_thread = SpeechToTextThread()
        self.speech_thread.finished.connect(self.on_speech_recognized)
        self.speech_thread.error.connect(self.show_error)
    
    def setup_connections(self):
        self.translate_btn.clicked.connect(self.translate_text)
        self.clear_btn.clicked.connect(self.clear_text)
        self.mic_btn.clicked.connect(self.start_speech_recognition)
        self.swap_btn.clicked.connect(self.swap_languages)
        self.speak_src_btn.clicked.connect(lambda: self.text_to_speech(self.src_text.toPlainText(), self.get_src_lang()))
        self.speak_dest_btn.clicked.connect(lambda: self.text_to_speech(self.dest_text.toPlainText(), self.get_dest_lang()))
        
        # Connect speech recognition signals
        self.speech_thread.listening.connect(lambda: self.status_bar.showMessage("Listening... Speak now"))
        self.speech_thread.recognizing.connect(lambda: self.status_bar.showMessage("Processing speech..."))
        self.speech_thread.finished.connect(self.on_speech_recognized)
        self.speech_thread.error.connect(self.show_error)
    
    def get_src_lang(self):
        return self.src_lang_combo.currentData()
    
    def get_dest_lang(self):
        return self.dest_lang_combo.currentData()
    
    def translate_text(self):
        text = self.src_text.toPlainText().strip()
        if not text:
            self.show_error("Please enter some text to translate")
            return
        
        try:
            self.status_bar.showMessage("Translating...")
            src_lang = self.get_src_lang()
            dest_lang = self.get_dest_lang()
            
            if src_lang == "auto":
                detected = self.translator.detect(text)
                src_lang = detected.lang
                # Update the source language combo box
                index = self.src_lang_combo.findData(src_lang)
                if index >= 0:
                    self.src_lang_combo.setCurrentIndex(index)
            
            # Split long text into chunks to avoid request size limits
            max_chunk_size = 5000
            if len(text) > max_chunk_size:
                chunks = [text[i:i+max_chunk_size] for i in range(0, len(text), max_chunk_size)]
                translations = []
                for chunk in chunks:
                    translation = self.translator.translate(chunk, src=src_lang, dest=dest_lang)
                    translations.append(translation.text)
                translated_text = ' '.join(translations)
            else:
                translation = self.translator.translate(text, src=src_lang, dest=dest_lang)
                translated_text = translation.text
                
            self.dest_text.setPlainText(translated_text)
            self.status_bar.showMessage("Translation successful")
            
            # Auto-scroll to the bottom
            self.dest_text.verticalScrollBar().setValue(self.dest_text.verticalScrollBar().maximum())
            
        except Exception as e:
            self.show_error(f"Translation error: {str(e)}")
            # If there's an error, still try to enable the buttons
            self.mic_btn.setEnabled(True)
            self.translate_btn.setEnabled(True)
    
    def clear_text(self):
        self.src_text.clear()
        self.dest_text.clear()
        self.status_bar.clearMessage()
    
    def start_speech_recognition(self):
        self.mic_btn.setEnabled(False)
        self.translate_btn.setEnabled(False)
        self.speech_thread.start()
    
    def on_speech_recognized(self, text):
        self.src_text.setPlainText(text)
        self.mic_btn.setEnabled(True)
        self.translate_btn.setEnabled(True)
        self.translate_text()
        self.status_bar.showMessage("Speech recognized and translated")
    
    def show_error(self, message):
        self.status_bar.showMessage(f"Error: {message}")
        self.mic_btn.setEnabled(True)
        self.translate_btn.setEnabled(True)
        # Flash the status bar to draw attention
        self.status_bar.setStyleSheet("background-color: #ffdddd; color: #cc0000;")
        QTimer.singleShot(2000, lambda: self.status_bar.setStyleSheet(""))
    
    def swap_languages(self):
        # Get current indices
        src_index = self.src_lang_combo.currentIndex()
        dest_index = self.dest_lang_combo.currentIndex()
        
        # Don't swap if source is auto-detect
        if src_index == 0:
            return
            
        # Get the text content
        src_text = self.src_text.toPlainText()
        dest_text = self.dest_text.toPlainText()
        
        # Swap languages
        self.src_lang_combo.setCurrentIndex(dest_index + 1)  # +1 because of auto-detect
        self.dest_lang_combo.setCurrentIndex(src_index - 1)  # -1 because of auto-detect
        
        # Swap text content if there's a translation
        if dest_text:
            self.src_text.setPlainText(dest_text)
            self.dest_text.setPlainText(src_text)
    
    def text_to_speech(self, text, lang):
        if not text:
            self.show_error("No text to speak")
            return
        
        try:
            # Initialize pygame mixer if not already initialized
            if not pygame.get_init():
                pygame.init()
                mixer.init()
            
            # Create a temporary file
            with tempfile.NamedTemporaryFile(delete=False, suffix='.mp3') as fp:
                temp_file = fp.name
            
            # Generate speech
            self.status_bar.showMessage("Generating speech...")
            tts = gTTS(text=text, lang=lang, slow=False)
            tts.save(temp_file)
            
            # Play the audio using pygame
            try:
                mixer.music.load(temp_file)
                mixer.music.play()
                
                # Wait for the audio to finish playing
                while mixer.music.get_busy():
                    pygame.time.Clock().tick(10)
                
            except Exception as e:
                self.show_error(f"Audio playback error: {str(e)}")
            finally:
                # Clean up
                try:
                    mixer.music.unload()
                    os.unlink(temp_file)
                except Exception as e:
                    print(f"Error cleaning up: {e}")
            
        except Exception as e:
            self.show_error(f"Text-to-speech error: {str(e)}")
        finally:
            self.status_bar.showMessage("Ready")

def main():
    app = QApplication(sys.argv)
    
    # Set application style
    app.setStyle('Fusion')
    
    # Create and show the main window
    window = TranslatorApp()
    window.show()
    
    sys.exit(app.exec())

if __name__ == '__main__':
    main()
