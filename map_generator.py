import threading
import time
import math
import queue
import logging
import random

# CONFIGURATION 
MAP_WIDTH = 1024        
MAP_HEIGHT = 1024       
CHUNK_SIZE = 64         
NUM_WORKERS = 4         

GLITCH_CHANCE = 0.05 

logging.basicConfig(level=logging.INFO, format='[%(threadName)s] %(message)s')

# Colors
COLOR_DEEP_WATER = (0, 0, 139)
COLOR_WATER = (0, 0, 255)
COLOR_SAND = (238, 214, 175)
COLOR_GRASS = (34, 139, 34)
COLOR_MOUNTAIN = (139, 69, 19)
COLOR_SNOW = (255, 255, 255)

# SHARED DATA 
class MapData:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.pixels = [(0, 0, 0)] * (width * height)

    def set_chunk_pixels(self, start_x, start_y, pixel_data):
        local_idx = 0
        for y in range(start_y, min(start_y + CHUNK_SIZE, self.height)):
            for x in range(start_x, min(start_x + CHUNK_SIZE, self.width)):
                if local_idx < len(pixel_data):
                    global_idx = y * self.width + x
                    self.pixels[global_idx] = pixel_data[local_idx]
                    local_idx += 1

# THREADS 

class TerrainGenerator(threading.Thread):
    """
    PRODUCER: Generates terrain. Occasionally simulates "data corruption".
    """
    def __init__(self, task_queue, result_queue):
        super().__init__()
        self.task_queue = task_queue
        self.result_queue = result_queue
        self.daemon = True

    def run(self):
        while True:
            try:
                start_x, start_y = self.task_queue.get(timeout=1)
            except queue.Empty:
                return

            chunk_pixels = self.calculate_terrain(start_x, start_y)
            
            if random.random() < GLITCH_CHANCE:
                dirty_idx = random.randint(0, len(chunk_pixels)-1)
                chunk_pixels[dirty_idx] = (-1, 500, -50) 
                logging.debug(f"Simulated glitch at chunk {start_x},{start_y}")

            self.result_queue.put((start_x, start_y, chunk_pixels))
            self.task_queue.task_done()

    def calculate_terrain(self, start_x, start_y):
        pixels = []
        for y in range(start_y, min(start_y + CHUNK_SIZE, MAP_HEIGHT)):
            for x in range(start_x, min(start_x + CHUNK_SIZE, MAP_WIDTH)):
                
                nx = x / 200.0
                ny = y / 200.0
                height = math.sin(nx) * math.cos(ny)
                height += 0.5 * math.sin(nx * 3 + ny)
                height = (height + 1.5) / 3.0
                height = max(0.0, min(1.0, height))

                if height < 0.3: color = COLOR_DEEP_WATER
                elif height < 0.4: color = COLOR_WATER
                elif height < 0.45: color = COLOR_SAND
                elif height < 0.7: color = COLOR_GRASS
                elif height < 0.85: color = COLOR_MOUNTAIN
                else: color = COLOR_SNOW
                
                pixels.append(color)
        return pixels

class ChunkValidator(threading.Thread):
    """
    CONSUMER: Validates data. Performs 'Sanitization' (Repair) if needed.
    """
    def __init__(self, result_queue, map_data, total_chunks):
        super().__init__(name="Validator")
        self.result_queue = result_queue
        self.map_data = map_data
        self.total_chunks = total_chunks
        self.processed_count = 0
        
        # Statistics
        self.stats = {
            "processed": 0,
            "corrupted_chunks": 0,
            "pixels_repaired": 0
        }

    def run(self):
        logging.info("Validator active. Waiting for data pipeline...")
        
        while self.processed_count < self.total_chunks:
            try:
                start_x, start_y, pixels = self.result_queue.get(timeout=2)
            except queue.Empty:
                continue

            # SANITIZATION STEP
            # Try to repair the chunk instead of discarding it
            clean_pixels, repairs = self.sanitize_chunk(pixels)
            
            if repairs > 0:
                self.stats["corrupted_chunks"] += 1
                self.stats["pixels_repaired"] += repairs
                logging.warning(f"Chunk at {start_x},{start_y} was CORRUPTED. Repaired {repairs} pixels.")

            self.map_data.set_chunk_pixels(start_x, start_y, clean_pixels)
            
            self.processed_count += 1
            self.stats["processed"] += 1
            
            if self.processed_count % 15 == 0:
                print(f"Pipeline Progress: {self.processed_count}/{self.total_chunks}")
            
            self.result_queue.task_done()

    def sanitize_chunk(self, pixels):
        """Checks for invalid colors and fixes them."""
        clean_pixels = []
        repairs = 0
        
        for p in pixels:
            # Check if tuple is valid RGB (0-255)
            if len(p) == 3 and all(0 <= val <= 255 for val in p):
                clean_pixels.append(p)
            else:
                clean_pixels.append((255, 0, 255)) 
                repairs += 1
                
        return clean_pixels, repairs

    def write_report(self):
        """Saves statistics to disk."""
        with open("run_report.txt", "w") as f:
            f.write("--- GENERATION REPORT ---\n")
            f.write(f"Total Chunks: {self.stats['processed']}\n")
            f.write(f"Corrupted Chunks Detected: {self.stats['corrupted_chunks']}\n")
            f.write(f"Total Pixels Repaired: {self.stats['pixels_repaired']}\n")
            f.write("Status: SUCCESS\n")

# EXPORT 
def save_ppm(map_data):
    logging.info("Writing image to disk...")
    try:
        with open("terrain_map.ppm", 'w') as f:
            f.write(f"P3\n{map_data.width} {map_data.height}\n255\n")
            for r, g, b in map_data.pixels:
                f.write(f"{r} {g} {b} ")
        logging.info("Image saved: terrain_map.ppm")
    except Exception as e:
        logging.error(f"Failed to save image: {e}")

# MAIN
if __name__ == "__main__":
    print(" MAP GENERATOR ")
    
    task_queue = queue.Queue()
    result_queue = queue.Queue()
    shared_map = MapData(MAP_WIDTH, MAP_HEIGHT)

    total_chunks = 0
    for y in range(0, MAP_HEIGHT, CHUNK_SIZE):
        for x in range(0, MAP_WIDTH, CHUNK_SIZE):
            task_queue.put((x, y))
            total_chunks += 1

    workers = []
    for i in range(NUM_WORKERS):
        w = TerrainGenerator(task_queue, result_queue)
        w.name = f"Gen-{i+1}"
        workers.append(w)
        w.start()

    validator = ChunkValidator(result_queue, shared_map, total_chunks)
    validator.start()

    task_queue.join()
    result_queue.join()
    validator.join()

    save_ppm(shared_map)
    validator.write_report()
    
    print("\n--- JOB DONE ---")
    print("1. See 'terrain_map.ppm' for visual result.")
    print("2. See 'run_report.txt' for validation statistics.")