package com.reviewer.service;

import com.reviewer.entity.*;
import com.reviewer.repository.*;
import com.reviewer.agent.*;
import com.reviewer.enums.*;
import com.fasterxml.jackson.databind.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import org.springframework.dao.DataIntegrityViolationException;

import java.time.Instant;
import java.util.*;

@Service
public class TaskService {
    private final ReviewTaskRepository tasks;
    private final ReviewTaskImageRepository images;
    private final ReviewSessionRepository sessions;
    private final ReviewResultRepository results;
    private final ReviewLogRepository logs;
    private final AgentAuditRepository audits;
    private final AgentFeedbackRepository feedback;
    private final AgentPlanRepository plans;
    private final AgentProposalRepository proposals;
    private final UserRepository users;
    private final AuthService auth;
    private final QueueService queue;
    private final ObjectMapper mapper;

    public TaskService(ReviewTaskRepository tasks, ReviewTaskImageRepository images, ReviewSessionRepository sessions, ReviewResultRepository results, ReviewLogRepository logs, AgentAuditRepository audits, AgentFeedbackRepository feedback, AgentPlanRepository plans, AgentProposalRepository proposals, UserRepository users, AuthService auth, QueueService queue, ObjectMapper mapper) {
        this.tasks = tasks;
        this.images = images;
        this.sessions = sessions;
        this.results = results;
        this.logs = logs;
        this.audits = audits;
        this.feedback = feedback;
        this.plans = plans;
        this.proposals = proposals;
        this.users = users;
        this.auth = auth;
        this.queue = queue;
        this.mapper = mapper;
    }

    public void admin() {
        if (!"ADMIN".equals(auth.current().role)) throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Admin only");
    }

    @Transactional
    public void delete(Long id, String confirmName) {
        admin();
        var task = tasks.lock(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Task not found"));
        var taskSessions = sessions.lockByTaskId(id);
        if (queue.version().equals(task.queueVersion) && !taskSessions.isEmpty()
                && (confirmName == null || !task.name.equals(confirmName.trim())))
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Nhiệm vụ đã có phiên kiểm duyệt. Vui lòng tải lại trang và nhập đúng tên nhiệm vụ để xóa.");
        audits.deleteByTaskId(id);
        feedback.deleteByTaskId(id);
        plans.deleteByTaskId(id);
        proposals.deleteByTaskId(id);
        logs.deleteByTaskId(id);
        results.deleteByTaskId(id);
        sessions.deleteByTaskId(id);
        images.deleteByTaskId(id);
        tasks.deleteTaskById(id);
    }

    public record Create(String name, Long assignedTo, Integer startIndex, Integer endIndex, String datasetVersion,
                         String modelVersion, JsonNode thresholds) {
    }

    @Transactional
    public Object create(Create req) {
        admin();
        if (req.name() == null || req.name().isBlank() || req.name().length() > 255 || req.assignedTo() == null || req.startIndex() == null || req.endIndex() == null)
            throw new IllegalArgumentException("Invalid task");
        var user = users.findById(req.assignedTo()).orElseThrow(() -> new IllegalArgumentException("User not found"));
        if (req.datasetVersion() != null && req.datasetVersion().length() > 100)
            throw new IllegalArgumentException("Dataset version max 100 characters");
        if (req.modelVersion() != null && req.modelVersion().length() > 255)
            throw new IllegalArgumentException("Model version max 255 characters");
        if (req.thresholds() != null && !req.thresholds().isNull() && !req.thresholds().isObject())
            throw new IllegalArgumentException("Threshold config must be a JSON object");
        if (!"USER".equals(user.role)) throw new IllegalArgumentException("Assign to USER");
        var all = queue.ordered(ReviewMode.SEQUENTIAL, true);
        int start = req.startIndex(), end = req.endIndex();
        if (start < 1 || end < start || end > all.size()) throw new IllegalArgumentException("Invalid range");
        var ids = all.subList(start - 1, end).stream().map(n -> n.path("image_id").asText()).toList();
        if (images.existsByQueueVersionAndImageIdIn(queue.version(), ids)) throw conflict();
        ReviewTask t = new ReviewTask();
        t.name = req.name().trim();
        t.assignedTo = user.id;
        t.createdBy = auth.current().id;
        t.queueVersion = queue.version();
        t.datasetVersion = known(req.datasetVersion(), queue.datasetVersion());
        t.startIndex = start;
        t.endIndex = end;
        t.createdAt = Instant.now();
        var trace = mapper.createObjectNode();
        trace.put("dataset", queue.datasetName());
        trace.put("split", queue.split());
        trace.put("dataset_version", t.datasetVersion);
        trace.put("source_queue_version", queue.sourceVersion());
        trace.put("schema_version", queue.schema());
        trace.put("queue_sha256", queue.version());
        trace.put("model_version", known(req.modelVersion(), "unknown"));
        trace.set("threshold_config", req.thresholds() == null ? mapper.getNodeFactory().nullNode() : req.thresholds());
        t.traceability = trace.toString();
        tasks.saveAndFlush(t);
        var rows = new ArrayList<ReviewTaskImage>();
        for (int i = 0; i < ids.size(); i++) {
            var row = new ReviewTaskImage();
            row.taskId = t.id;
            row.queueVersion = t.queueVersion;
            row.imageId = ids.get(i);
            row.assignedOrder = start + i;
            rows.add(row);
        }
        try {
            images.saveAllAndFlush(rows);
        } catch (DataIntegrityViolationException e) {
            throw conflict();
        }
        return view(t);
    }

    private String known(String value, String fallback) {
        return value == null || value.isBlank() ? fallback : value.trim();
    }

    private ResponseStatusException conflict() {
        return new ResponseStatusException(HttpStatus.CONFLICT, "Khoảng ảnh đã được phân công trong hàng đợi này");
    }

    public ReviewTask lockOwned(Long id) {
        var t = tasks.lock(id)
                .orElseThrow(() -> new ResponseStatusException(
                        HttpStatus.NOT_FOUND,
                        "Task not found"
                ));

        var user = auth.current();

        System.out.println("========== TASK DEBUG ==========");
        System.out.println("Task ID: " + t.id);
        System.out.println("Assigned to: " + t.assignedTo);
        System.out.println("Current user ID: " + user.id);
        System.out.println("Current username: " + user.username);
        System.out.println("Current role: " + user.role);
        System.out.println("================================");

        if (!"USER".equals(user.role)
                || !Objects.equals(t.assignedTo, user.id)) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN,
                    "Task not assigned to you"
            );
        }

        if (!queue.version().equals(t.queueVersion)) {
            throw new ResponseStatusException(
                    HttpStatus.CONFLICT,
                    "Queue version changed"
            );
        }

        return t;
    }

    public Set<String> ids(Long taskId) {
        return new HashSet<>(images.imageIds(taskId));
    }

    public void checkImage(Long taskId, String imageId) {
        if (taskId == null || !images.existsByTaskIdAndImageId(taskId, imageId))
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "Image not assigned to task");
    }

    public List<?> list() {
        var u = auth.current();
        return ("ADMIN".equals(u.role) ? tasks.findAll() : tasks.findByAssignedToOrderByIdDesc(u.id)).stream().map(this::view).toList();
    }

    private Map<String, Object> view(ReviewTask t) {
        var m = new LinkedHashMap<String, Object>();
        m.put("id", t.id);
        m.put("name", t.name);
        m.put("assigned_to", t.assignedTo);
        m.put("username", users.findById(t.assignedTo).map(u -> u.username).orElse("unknown"));
        m.put("start_index", t.startIndex);
        m.put("end_index", t.endIndex);
        m.put("total_images", t.endIndex - t.startIndex + 1);
        m.put("queue_version", t.queueVersion);
        m.put("dataset_version", t.datasetVersion);
        m.put("current_queue", t.queueVersion.equals(queue.version()));
        m.put("traceability", t.traceability);
        var s = sessions.findByActiveTaskId(t.id).orElse(null);
        var last = sessions.findFirstByTaskIdOrderByIdDesc(t.id).orElse(null);
        long done = results.countByFinalTaskId(t.id);
        m.put("session_id", s != null ? s.id : last == null ? null : last.id);
        m.put("session_blind", s != null ? Boolean.valueOf(s.blind) : last == null ? null : Boolean.valueOf(last.blind));
        m.put("status", s != null ? "active" : done == t.endIndex - t.startIndex + 1 ? "completed" : last == null ? "pending" : "partial");
        m.put("processed", done);
        return m;
    }

    public List<?> users() {
        admin();
        return users.findAll().stream().map(u -> Map.of("id", u.id, "username", u.username, "role", u.role)).toList();
    }
}
