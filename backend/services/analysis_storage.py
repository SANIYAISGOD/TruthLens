"""
Analysis Storage Service
Stores and retrieves fact-check analyses
"""

import os
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
import sqlite3
from pathlib import Path


class AnalysisStorage:
    """Store and retrieve fact-check analyses"""
    
    def __init__(self, db_path: str = None):
        """
        Initialize storage
        
        Args:
            db_path: Path to SQLite database (default: data/analyses.db)
        """
        if db_path is None:
            data_dir = Path(__file__).parent.parent / 'data'
            data_dir.mkdir(exist_ok=True)
            db_path = str(data_dir / 'analyses.db')
        
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize database schema"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                original_text TEXT NOT NULL,
                keywords TEXT,
                verdict TEXT,
                confidence INTEGER,
                bias_leaning TEXT,
                summary TEXT,
                full_result TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_created_at ON analyses(created_at DESC)
        ''')
        
        cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_verdict ON analyses(verdict)
        ''')
        
        conn.commit()
        conn.close()
    
    def save_analysis(self, analysis_id: str, data: Dict[str, Any]) -> bool:
        """
        Save an analysis result
        
        Args:
            analysis_id: Unique identifier for the analysis
            data: Analysis data to store
            
        Returns:
            True if successful
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO analyses 
                (id, original_text, keywords, verdict, confidence, bias_leaning, summary, full_result, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                analysis_id,
                data.get('originalText', '')[:5000],  # Limit text size
                json.dumps(data.get('keywords', [])),
                data.get('verdict', 'unknown'),
                data.get('confidence', 0),
                data.get('bias', {}).get('leaning', 'unknown') if isinstance(data.get('bias'), dict) else 'unknown',
                data.get('summary', ''),
                json.dumps(data),
                data.get('timestamp', datetime.utcnow().isoformat())
            ))
            
            conn.commit()
            conn.close()
            return True
            
        except Exception as e:
            print(f"Error saving analysis: {e}")
            return False
    
    def get_analysis(self, analysis_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve an analysis by ID
        
        Args:
            analysis_id: The analysis ID to retrieve
            
        Returns:
            Analysis data or None if not found
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute(
                'SELECT full_result FROM analyses WHERE id = ?',
                (analysis_id,)
            )
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return json.loads(row[0])
            return None
            
        except Exception as e:
            print(f"Error retrieving analysis: {e}")
            return None
    
    def get_recent(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get recent analyses
        
        Args:
            limit: Maximum number of results
            
        Returns:
            List of analysis summaries
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, original_text, verdict, confidence, bias_leaning, created_at
                FROM analyses
                ORDER BY created_at DESC
                LIMIT ?
            ''', (limit,))
            
            rows = cursor.fetchall()
            conn.close()
            
            results = []
            for row in rows:
                results.append({
                    'id': row[0],
                    'textPreview': row[1][:100] + '...' if len(row[1]) > 100 else row[1],
                    'verdict': row[2],
                    'confidence': row[3],
                    'biasLeaning': row[4],
                    'createdAt': row[5]
                })
            
            return results
            
        except Exception as e:
            print(f"Error getting recent analyses: {e}")
            return []
    
    def search(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Search analyses by text content
        
        Args:
            query: Search query
            limit: Maximum results
            
        Returns:
            List of matching analyses
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id, original_text, verdict, confidence, created_at
                FROM analyses
                WHERE original_text LIKE ?
                ORDER BY created_at DESC
                LIMIT ?
            ''', (f'%{query}%', limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            results = []
            for row in rows:
                results.append({
                    'id': row[0],
                    'textPreview': row[1][:100] + '...',
                    'verdict': row[2],
                    'confidence': row[3],
                    'createdAt': row[4]
                })
            
            return results
            
        except Exception as e:
            print(f"Error searching analyses: {e}")
            return []
    
    def get_stats(self) -> Dict[str, Any]:
        """Get analysis statistics"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Total count
            cursor.execute('SELECT COUNT(*) FROM analyses')
            total = cursor.fetchone()[0]
            
            # Verdict breakdown
            cursor.execute('''
                SELECT verdict, COUNT(*) as count
                FROM analyses
                GROUP BY verdict
            ''')
            verdicts = dict(cursor.fetchall())
            
            # Bias breakdown
            cursor.execute('''
                SELECT bias_leaning, COUNT(*) as count
                FROM analyses
                GROUP BY bias_leaning
            ''')
            biases = dict(cursor.fetchall())
            
            # Average confidence
            cursor.execute('SELECT AVG(confidence) FROM analyses')
            avg_confidence = cursor.fetchone()[0] or 0
            
            conn.close()
            
            return {
                'total': total,
                'verdicts': verdicts,
                'biases': biases,
                'averageConfidence': round(avg_confidence, 1)
            }
            
        except Exception as e:
            print(f"Error getting stats: {e}")
            return {}
    
    def delete_analysis(self, analysis_id: str) -> bool:
        """Delete an analysis"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('DELETE FROM analyses WHERE id = ?', (analysis_id,))
            
            conn.commit()
            deleted = cursor.rowcount > 0
            conn.close()
            
            return deleted
            
        except Exception as e:
            print(f"Error deleting analysis: {e}")
            return False
    
    def clear_old(self, days: int = 30) -> int:
        """
        Clear analyses older than specified days
        
        Args:
            days: Number of days to keep
            
        Returns:
            Number of deleted records
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                DELETE FROM analyses
                WHERE created_at < datetime('now', '-' || ? || ' days')
            ''', (days,))
            
            deleted = cursor.rowcount
            conn.commit()
            conn.close()
            
            return deleted
            
        except Exception as e:
            print(f"Error clearing old analyses: {e}")
            return 0


# For testing
if __name__ == '__main__':
    storage = AnalysisStorage()
    
    # Test save
    test_data = {
        'originalText': 'This is a test news article about important events.',
        'keywords': ['test', 'news', 'events'],
        'verdict': 'true',
        'confidence': 75,
        'bias': {'leaning': 'center'},
        'summary': 'Test analysis completed successfully.'
    }
    
    storage.save_analysis('test123', test_data)
    
    # Test retrieve
    retrieved = storage.get_analysis('test123')
    print(f"Retrieved: {retrieved}")
    
    # Test recent
    recent = storage.get_recent(5)
    print(f"Recent: {recent}")
    
    # Test stats
    stats = storage.get_stats()
    print(f"Stats: {stats}")
