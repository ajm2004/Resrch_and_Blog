"""Task manager for BabyAGI autonomous research."""

import asyncio
import heapq
import logging
from typing import List, Dict, Optional
from datetime import datetime

from config.models import Task, TaskStatus

logger = logging.getLogger(__name__)

class TaskManager:
    """Manages task queue and execution for BabyAGI."""
    
    def __init__(self):
        self.task_queue = []  # Priority queue: (priority, timestamp, task)
        self.completed_tasks = {}  # task_id -> Task
        self.active_task = None
        self._counter = 0  # For stable sorting
    
    async def add_task(self, task: Task) -> None:
        """Add a task to the queue."""
        self._counter += 1
        # Use negative priority for min-heap (lower priority number = higher priority)
        heapq.heappush(
            self.task_queue, 
            (-task.priority, self._counter, task)
        )
        logger.debug(f"Added task: {task.description} (priority: {task.priority})")
    
    async def get_next_task(self) -> Optional[Task]:
        """Get the next highest priority task."""
        while self.task_queue:
            _, _, task = heapq.heappop(self.task_queue)
            
            # Check if dependencies are satisfied
            if self._dependencies_satisfied(task):
                self.active_task = task
                task.status = TaskStatus.IN_PROGRESS
                task.started_at = datetime.utcnow()
                logger.debug(f"Starting task: {task.description}")
                return task
            else:
                # Put task back with lower priority
                task.priority += 1
                await self.add_task(task)
        
        return None
    
    async def update_task(self, task: Task) -> None:
        """Update a task's status and store if completed."""
        if task.status == TaskStatus.COMPLETED:
            self.completed_tasks[task.id] = task
            logger.debug(f"Completed task: {task.description}")
        elif task.status == TaskStatus.FAILED:
            logger.warning(f"Failed task: {task.description} - {task.error_message}")
        
        if self.active_task and self.active_task.id == task.id:
            self.active_task = None
    
    def _dependencies_satisfied(self, task: Task) -> bool:
        """Check if all task dependencies are completed."""
        for dep_id in task.dependencies:
            if dep_id not in self.completed_tasks:
                return False
            if self.completed_tasks[dep_id].status != TaskStatus.COMPLETED:
                return False
        return True
    
    async def get_completed_tasks(self) -> List[Task]:
        """Get all completed tasks."""
        return list(self.completed_tasks.values())
    
    async def get_queue_status(self) -> Dict[str, int]:
        """Get current queue status."""
        return {
            "pending": len(self.task_queue),
            "completed": len(self.completed_tasks),
            "active": 1 if self.active_task else 0
        }
    
    async def clear_queue(self) -> None:
        """Clear all tasks from queue (for testing/reset)."""
        self.task_queue.clear()
        self.completed_tasks.clear()
        self.active_task = None
        logger.info("Task queue cleared")
