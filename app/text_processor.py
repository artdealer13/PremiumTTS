"""Text processing utilities"""
import re
from typing import List

def split_text(text: str, max_length: int = 4000) -> List[str]:
    """Split text into manageable chunks"""
    if len(text) <= max_length:
        return [text]
    
    # Split by paragraphs first
    paragraphs = text.split('\n\n')
    chunks = []
    current_chunk = ""
    
    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        
        if len(current_chunk) + len(paragraph) + 2 <= max_length:
            current_chunk += ('\n\n' if current_chunk else '') + paragraph
        else:
            if current_chunk:
                chunks.append(current_chunk.strip())
            
            if len(paragraph) <= max_length:
                current_chunk = paragraph
            else:
                # Split large paragraph by sentences
                sentences = re.split(r'([.!?]+)', paragraph)
                sentence_chunk = ""
                
                for i in range(0, len(sentences), 2):
                    if i + 1 < len(sentences):
                        sentence = sentences[i] + sentences[i + 1]
                    else:
                        sentence = sentences[i]
                    
                    sentence = sentence.strip()
                    if not sentence:
                        continue
                    
                    if len(sentence_chunk) + len(sentence) + 1 <= max_length:
                        sentence_chunk += (' ' if sentence_chunk else '') + sentence
                    else:
                        if sentence_chunk:
                            chunks.append(sentence_chunk.strip())
                        
                        # Handle very long sentences - split by words
                        if len(sentence) > max_length:
                            words = sentence.split()
                            word_chunk = ""
                            for word in words:
                                if len(word_chunk) + len(word) + 1 <= max_length:
                                    word_chunk += (' ' if word_chunk else '') + word
                                else:
                                    if word_chunk:
                                        chunks.append(word_chunk.strip())
                                    word_chunk = word
                            sentence_chunk = word_chunk
                        else:
                            sentence_chunk = sentence
                
                current_chunk = sentence_chunk
    
    if current_chunk:
        chunks.append(current_chunk.strip())
    
    return [chunk for chunk in chunks if chunk.strip()]
