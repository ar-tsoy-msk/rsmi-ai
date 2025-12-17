import redis
from typing import Optional, Dict, List

class RoomInterpreterCache:
    def __init__(self):
        self.r = redis.Redis(host='localhost', port=6379, decode_responses=True)
        self.key_prefix = 'room_interpreter'
    
    def _get_key(self, room: str) -> str:
        """Generate Redis key for room"""
        return f'{self.key_prefix}:{room}'
    
    # CREATE/UPDATE Operations
    
    def store_interpreter(self, room: str, interpreter_identity: str, 
                         lang: Optional[str] = None, 
                         int_sub_lang: Optional[str] = None,
                         ttl: int = 36000) -> bool:
        """
        Store interpreter data for a room as hash
        
        Args:
            room: Room identifier
            interpreter_identity: Interpreter identity
            lang: Language (optional)
            int_sub_lang: Interpreter sub-language (optional)
            ttl: Time to live in seconds (default 1 hour)
        
        Returns:
            bool: True if stored successfully
        """
        key = self._get_key(room)
        
        data = {
            'room': room,
            'interpreter_identity': interpreter_identity,
            'lang': lang or '',
            'int_sub_lang': int_sub_lang or ''
        }
        
        # Store as hash
        self.r.hset(key, mapping=data)
        
        # Set expiration
        self.r.expire(key, ttl)
        
        return True
    
    def store_multiple_interpreters(self, interpreters: List[Dict]) -> int:
        """
        Store multiple interpreters at once
        
        Args:
            interpreters: List of interpreter dicts with keys:
                         room, interpreter_identity, lang, int_sub_lang
        
        Returns:
            int: Number of interpreters stored
        """
        count = 0
        for interp in interpreters:
            self.store_interpreter(
                room=interp['room'],
                interpreter_identity=interp['interpreter_identity'],
                lang=interp.get('lang'),
                int_sub_lang=interp.get('int_sub_lang')
            )
            count += 1
        return count
    
    # CHECK Operations
    
    def room_exists(self, room: str) -> bool:
        """
        Check if room has cached interpreter data
        
        Args:
            room: Room identifier
        
        Returns:
            bool: True if room exists in cache
        """
        key = self._get_key(room)
        return self.r.exists(key) > 0
    
    def has_field(self, room: str, field: str) -> bool:
        """
        Check if specific field exists for room
        
        Args:
            room: Room identifier
            field: Field name (e.g., 'lang', 'interpreter_identity')
        
        Returns:
            bool: True if field exists and has value
        """
        key = self._get_key(room)
        return self.r.hexists(key, field)
    
    # GET Operations
    
    def get_interpreter_identity(self, room: str) -> Optional[str]:
        """
        Get interpreter identity for a room
        
        Args:
            room: Room identifier
        
        Returns:
            str or None: Interpreter identity if exists
        """
        key = self._get_key(room)
        return self.r.hget(key, 'interpreter_identity')
    
    def get_lang(self, room: str) -> Optional[str]:
        """
        Get language for a room
        
        Args:
            room: Room identifier
        
        Returns:
            str or None: Language if exists
        """
        key = self._get_key(room)
        lang = self.r.hget(key, 'lang')
        return lang if lang else None
    
    def get_int_sub_lang(self, room: str) -> Optional[str]:
        """
        Get interpreter sub-language for a room
        
        Args:
            room: Room identifier
        
        Returns:
            str or None: Sub-language if exists
        """
        key = self._get_key(room)
        sub_lang = self.r.hget(key, 'int_sub_lang')
        return sub_lang if sub_lang else None
    
    def get_room_data(self, room: str) -> Optional[Dict]:
        """
        Get all interpreter data for a room
        
        Args:
            room: Room identifier
        
        Returns:
            dict or None: All room data if exists, None otherwise
        """
        key = self._get_key(room)
        data = self.r.hgetall(key)
        
        if not data:
            return None
        
        # Convert empty strings to None
        return {
            'room': data.get('room'),
            'interpreter_identity': data.get('interpreter_identity'),
            'lang': data.get('lang') or None,
            'int_sub_lang': data.get('int_sub_lang') or None
        }
    
    def get_specific_fields(self, room: str, *fields) -> Dict:
        """
        Get specific fields for a room
        
        Args:
            room: Room identifier
            fields: Field names to retrieve
        
        Returns:
            dict: Dictionary with requested fields
        """
        key = self._get_key(room)
        values = self.r.hmget(key, *fields)
        return dict(zip(fields, values))
    
    # UPDATE Operations
    
    def update_lang(self, room: str, lang: str, refresh_ttl: bool = True) -> bool:
        """
        Update language for a room
        
        Args:
            room: Room identifier
            lang: New language
            refresh_ttl: Whether to refresh expiration time
        
        Returns:
            bool: True if updated successfully
        """
        if not self.room_exists(room):
            return False
        
        key = self._get_key(room)
        self.r.hset(key, 'lang', lang)
        
        if refresh_ttl:
            self.r.expire(key, 3600)
        
        return True
    
    def update_int_sub_lang(self, room: str, int_sub_lang: str, 
                           refresh_ttl: bool = True) -> bool:
        """
        Update interpreter sub-language for a room
        
        Args:
            room: Room identifier
            int_sub_lang: New sub-language
            refresh_ttl: Whether to refresh expiration time
        
        Returns:
            bool: True if updated successfully
        """
        if not self.room_exists(room):
            return False
        
        key = self._get_key(room)
        self.r.hset(key, 'int_sub_lang', int_sub_lang)
        
        if refresh_ttl:
            self.r.expire(key, 3600)
        
        return True
    
    def update_interpreter_identity(self, room: str, interpreter_identity: str,
                                   refresh_ttl: bool = True) -> bool:
        """
        Update interpreter identity for a room
        
        Args:
            room: Room identifier
            interpreter_identity: New interpreter identity
            refresh_ttl: Whether to refresh expiration time
        
        Returns:
            bool: True if updated successfully
        """
        if not self.room_exists(room):
            return False
        
        key = self._get_key(room)
        self.r.hset(key, 'interpreter_identity', interpreter_identity)
        
        if refresh_ttl:
            self.r.expire(key, 3600)
        
        return True
    
    # DELETE Operations
    
    def delete_room(self, room: str) -> bool:
        """
        Delete all interpreter data for a room
        
        Args:
            room: Room identifier
        
        Returns:
            bool: True if deleted
        """
        key = self._get_key(room)
        return self.r.delete(key) > 0
    
    def delete_field(self, room: str, field: str) -> bool:
        """
        Delete specific field from room data
        
        Args:
            room: Room identifier
            field: Field name to delete
        
        Returns:
            bool: True if field was deleted
        """
        key = self._get_key(room)
        return self.r.hdel(key, field) > 0
    
    # UTILITY Operations
    
    def get_all_rooms(self) -> List[str]:
        """
        Get all cached room identifiers
        
        Returns:
            list: List of room identifiers
        """
        pattern = f'{self.key_prefix}:*'
        keys = self.r.keys(pattern)
        # Extract room name from key
        return [key.split(':', 1)[1] for key in keys]
    
    def get_ttl(self, room: str) -> int:
        """
        Get time to live for room cache
        
        Args:
            room: Room identifier
        
        Returns:
            int: Seconds until expiration, -1 if no expiry, -2 if doesn't exist
        """
        key = self._get_key(room)
        return self.r.ttl(key)
    
    def refresh_ttl(self, room: str, ttl: int = 3600) -> bool:
        """
        Refresh expiration time for room
        
        Args:
            room: Room identifier
            ttl: New time to live in seconds
        
        Returns:
            bool: True if refreshed
        """
        key = self._get_key(room)
        return self.r.expire(key, ttl)
    

# Usage

# # Initialize
# cache = RoomInterpreterCache()

# # ==================== STORE ====================

# # Store single interpreter
# cache.store_interpreter(
#     room='room_123',
#     interpreter_identity='interpreter_456',
#     lang='en',
#     int_sub_lang='us'
# )

# # Store with only required fields
# cache.store_interpreter(
#     room='room_456',
#     interpreter_identity='interpreter_789'
# )

# # Store multiple interpreters (e.g., from SQLite migration)
# interpreters = [
#     {
#         'room': 'room_001',
#         'interpreter_identity': 'interp_001',
#         'lang': 'en',
#         'int_sub_lang': 'us'
#     },
#     {
#         'room': 'room_002',
#         'interpreter_identity': 'interp_002',
#         'lang': 'es',
#         'int_sub_lang': 'mx'
#     }
# ]
# count = cache.store_multiple_interpreters(interpreters)
# print(f"Stored {count} interpreters")

# # ==================== CHECK ====================

# # Check if room exists
# if cache.room_exists('room_123'):
#     print("Room 123 is cached")

# # Check if specific field exists
# if cache.has_field('room_123', 'lang'):
#     print("Room 123 has language set")

# # ==================== GET ====================

# # Get individual values
# interpreter_id = cache.get_interpreter_identity('room_123')
# print(f"Interpreter: {interpreter_id}")  # interpreter_456

# lang = cache.get_lang('room_123')
# print(f"Language: {lang}")  # en

# sub_lang = cache.get_int_sub_lang('room_123')
# print(f"Sub-language: {sub_lang}")  # us

# # Get all data for room
# room_data = cache.get_room_data('room_123')
# if room_data:
#     print(room_data)
#     # {
#     #     'room': 'room_123',
#     #     'interpreter_identity': 'interpreter_456',
#     #     'lang': 'en',
#     #     'int_sub_lang': 'us'
#     # }

# # Get specific fields
# fields = cache.get_specific_fields('room_123', 'interpreter_identity', 'lang')
# print(fields)  # {'interpreter_identity': 'interpreter_456', 'lang': 'en'}

# # ==================== UPDATE ====================

# # Update language
# cache.update_lang('room_123', 'es')

# # Update sub-language without refreshing TTL
# cache.update_int_sub_lang('room_123', 'mx', refresh_ttl=False)

# # Update interpreter identity
# cache.update_interpreter_identity('room_123', 'new_interpreter_789')

# # ==================== DELETE ====================

# # Delete entire room data
# cache.delete_room('room_123')

# # Delete specific field
# cache.delete_field('room_123', 'int_sub_lang')

# # ==================== UTILITY ====================

# # Get all cached rooms
# all_rooms = cache.get_all_rooms()
# print(f"Cached rooms: {all_rooms}")

# # Get TTL
# ttl = cache.get_ttl('room_123')
# print(f"Expires in {ttl} seconds")

# # Refresh TTL
# cache.refresh_ttl('room_123', ttl=7200)  # Extend to 2 hours
