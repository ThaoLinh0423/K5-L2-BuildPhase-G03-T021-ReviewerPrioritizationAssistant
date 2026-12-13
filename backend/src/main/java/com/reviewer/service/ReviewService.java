package com.reviewer.service;
import com.reviewer.dto.*; import com.reviewer.entity.*; import com.reviewer.enums.*; import com.reviewer.repository.*; import com.fasterxml.jackson.databind.*; import org.springframework.stereotype.Service; import org.springframework.transaction.annotation.Transactional; import org.springframework.web.server.ResponseStatusException; import org.springframework.http.HttpStatus; import org.springframework.data.domain.*; import java.time.Instant; import java.util.*;
@Service public class ReviewService {
 private final ReviewSessionRepository sessions; private final ReviewResultRepository results; private final ReviewLogRepository logs; private final QueueService queue; private final ObjectMapper mapper; private final AuthService auth; private final TaskService tasks;
 public ReviewService(ReviewSessionRepository s,ReviewResultRepository r,ReviewLogRepository l,QueueService q,ObjectMapper m,AuthService auth,TaskService tasks){this.tasks=tasks;this.auth=auth;sessions=s;results=r;logs=l;queue=q;mapper=m;}
 public ReviewSession get(Long id){var u=auth.current();return ("ADMIN".equals(u.role)?sessions.findById(id):sessions.findByIdAndUserId(id,u.id)).orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND,"Session not found"));}
 private ReviewSession lock(Long id){if("ADMIN".equals(auth.current().role))throw new ResponseStatusException(HttpStatus.FORBIDDEN,"Admin history is read-only");return sessions.lockById(id,auth.current().id).orElseThrow(()->new ResponseStatusException(HttpStatus.NOT_FOUND,"Session not found"));}
 private ReviewSession active(Long id){ReviewSession s=lock(id);if(s.taskId==null)throw new ResponseStatusException(HttpStatus.CONFLICT,"Legacy session is read-only; use an assigned task");if(s.status!=SessionStatus.ACTIVE)throw new ResponseStatusException(HttpStatus.CONFLICT,"Session completed");if(!Objects.equals(s.queueVersion,queue.version()))throw new ResponseStatusException(HttpStatus.CONFLICT,"Queue version changed");return s;}
 @Transactional public SessionResponse create(SessionRequest req){var task=tasks.lockOwned(req.taskId());var previous=sessions.findByActiveTaskId(task.id);if(previous.isPresent())return SessionResponse.from(previous.get());if(results.countByFinalTaskId(task.id)>=task.endIndex-task.startIndex+1)throw new ResponseStatusException(HttpStatus.CONFLICT,"Task already reviewed");ReviewSession s=new ReviewSession();s.taskId=task.id;s.activeTaskId=task.id;s.traceability=task.traceability;var user=auth.current();s.userId=user.id;s.reviewerCode=user.username;s.mode=req.mode();s.blind=s.mode==ReviewMode.SEQUENTIAL;s.budgetPercent=req.budgetPercent();s.status=SessionStatus.ACTIVE;s.datasetVersion=task.datasetVersion;s.queueVersion=task.queueVersion;s.createdAt=Instant.now();sessions.save(s);log(s.id,null,"START",0,mapper.valueToTree(SessionResponse.from(s)).toString());return SessionResponse.from(s);}
 public Map<String,Object> list(int page,int size){if(page<0||size<1)throw new IllegalArgumentException("Invalid page or size");var u=auth.current();var pageable=PageRequest.of(page,Math.min(size,100),Sort.by("id").descending());var p="ADMIN".equals(u.role)?sessions.findAll(pageable):sessions.findByUserId(u.id,pageable);return Map.of("content",p.map(SessionResponse::from).getContent(),"total_elements",p.getTotalElements(),"total_pages",p.getTotalPages());}
 @Transactional public SessionResponse complete(Long id){ReviewSession s=lock(id);if(s.taskId==null)throw new ResponseStatusException(HttpStatus.CONFLICT,"Legacy session is read-only");if(s.status==SessionStatus.ACTIVE){s.status=SessionStatus.COMPLETED;s.activeTaskId=null;s.completedAt=Instant.now();log(id,null,"COMPLETE",0,"{}");}return SessionResponse.from(s);}
 @Transactional public SessionResponse settings(Long id,ReviewMode mode,Integer budget){ReviewSession s=active(id);if(mode!=null){if(s.blind&&mode!=ReviewMode.SEQUENTIAL)throw new IllegalArgumentException("Blind session cannot enable AI");if(!s.blind&&mode==ReviewMode.SEQUENTIAL)throw new IllegalArgumentException("Create a separate blind session for sequential review");s.mode=mode;log(id,null,"MODE",0,mode.json());}if(budget!=null){if(budget<5||budget>50)throw new IllegalArgumentException("Budget 5–50");s.budgetPercent=budget;log(id,null,"BUDGET",0,budget.toString());}return SessionResponse.from(s);}
 private List<JsonNode> ordered(ReviewSession s){if(s.taskId==null)throw new ResponseStatusException(HttpStatus.CONFLICT,"Legacy session is read-only");if(!Objects.equals(s.queueVersion,queue.version()))throw new ResponseStatusException(HttpStatus.CONFLICT,"Queue version changed");var ids=tasks.ids(s.taskId);ids.removeAll(results.previousFinalIds(s.taskId,s.id));return queue.ordered(s.mode,s.blind).stream().filter(n->ids.contains(n.path("image_id").asText())).toList();}
 public Map<String,Object> queue(Long id,int page,int size){var s=get(id);if(page<0||size<1||size>20)throw new IllegalArgumentException("page >= 0, size 1–20");var all=ordered(s);int from=(int)Math.min((long)page*size,all.size()),to=Math.min(from+size,all.size());var rows=new ArrayList<JsonNode>();Map<String,Integer> alternate=new HashMap<>();if(!s.blind){var ids=new HashSet<String>();for(var n:all)ids.add(n.path("image_id").asText());var other=queue.ordered(s.mode==ReviewMode.SAFETY?ReviewMode.STANDARD:ReviewMode.SAFETY,false);int rank=0;for(var n:other){String key=n.path("image_id").asText();if(ids.contains(key))alternate.put(key,++rank);}}for(int i=from;i<to;i++){var n=all.get(i);var row=queue.summary(n,s.blind,i+1);if(!s.blind)row.put("rank_delta",alternate.get(n.path("image_id").asText())-(i+1));rows.add(row);}return Map.of("content",rows,"total_elements",all.size(),"has_more",to<all.size());}
 private void checkScope(ReviewSession s,String image){tasks.checkImage(s.taskId,image);if(results.existsByFinalTaskIdAndImageIdAndSessionIdLessThan(s.taskId,image,s.id))throw new ResponseStatusException(HttpStatus.CONFLICT,"Image reviewed in an earlier session");}
 public JsonNode detail(Long id,String image){var s=get(id);checkVersion(s);checkScope(s,image);return queue.view(queue.image(image),s.blind);}
 private void checkVersion(ReviewSession s){if(s.taskId==null||!Objects.equals(s.queueVersion,queue.version()))throw new ResponseStatusException(HttpStatus.CONFLICT,"Queue version changed or legacy session");}
 public java.nio.file.Path imageFile(Long id,String image) throws java.io.IOException {var s=get(id);checkVersion(s);checkScope(s,image);return queue.path(image);}
 public Map<String,Object> budget(Long id){var s=get(id);var all=ordered(s);int k=(int)Math.ceil(all.size()*s.budgetPercent/100.0);var out=new LinkedHashMap<String,Object>();out.put("target",k);if(s.blind||all.stream().anyMatch(n->!n.path("calibrated_probability").isNumber()||n.path("calibrated_probability").asDouble()<0||n.path("calibrated_probability").asDouble()>1)){out.put("estimate",null);}else{double caught=all.subList(0,k).stream().mapToDouble(n->n.path("calibrated_probability").asDouble()).sum(),remaining=all.subList(k,all.size()).stream().mapToDouble(n->n.path("calibrated_probability").asDouble()).sum();out.put("estimate",Map.of("caught",caught,"remaining",remaining));}return out;}
 public List<Map<String,Object>> progress(Long id){get(id);return results.progress(id).stream().map(r->Map.<String,Object>of("image_id",r.getImageId(),"review_status",r.getReviewStatus().json())).toList();}
 public Map<String,Object> imageResult(Long id,String image){var s=get(id);checkVersion(s);checkScope(s,image);return results.findBySessionIdAndImageId(id,image).map(this::result).orElse(null);}
 public void log(Long id,String image,String action,long duration,String data){ReviewLog l=new ReviewLog();l.sessionId=id;l.imageId=image;l.action=action;l.durationMs=duration;l.eventData=data;l.createdAt=Instant.now();logs.save(l);}
 @Transactional public void event(Long id,String image,String action,long duration){var s=active(id);checkScope(s,image);queue.image(image);if(!Set.of("OPEN","EDIT","UNDO","NAVIGATE","LOAD").contains(action)||duration<0)throw new IllegalArgumentException("Invalid event");log(id,image,action,duration,"{}");}
 private static final Set<String> SUPPORTED_DECISIONS = Set.of("accepted", "modified", "dismissed");
 private static final Set<String> SUPPORTED_DECISION_SOURCES = Set.of("prediction", "refine", "reviewer", "luna");

 /**
  * Validates optional Phase 4 suggestion_decisions while preserving legacy records when omitted
  * and clearing when an empty array is sent explicitly.
  */
 private String validateSuggestionDecisions(ReviewSession s, JsonNode image, JsonNode rawDecisions, Set<String> labelIds, String existingStored) {
  if (rawDecisions == null || rawDecisions.isNull()) {
   if (existingStored != null) {
    for (JsonNode decision : parse(existingStored)) {
     JsonNode labelId = decision.get("label_id");
     if (labelId != null && !labelId.isNull() && !labelIds.contains(labelId.asText())) {
      throw new ResponseStatusException(HttpStatus.CONFLICT,
        "Nhãn bị xóa vẫn liên kết với quyết định đã lưu. Hãy cập nhật suggestion_decisions cùng với corrected_labels.");
     }
    }
   }
   return existingStored;
  }
  if (!rawDecisions.isArray()) throw new IllegalArgumentException("Suggestion decisions must be an array");
  if (s.blind) {
   if (!rawDecisions.isEmpty()) throw new IllegalArgumentException("Blind session cannot store AI suggestion decisions");
   return "[]";
  }
  if (rawDecisions.isEmpty()) return "[]";

  Map<String, String> candidateStatus = new HashMap<>();
  for (JsonNode box : image.path("boxes")) {
   String boxId = box.path("box_id").asText("");
   if (!boxId.isBlank()) candidateStatus.put(boxId, box.path("status").asText(""));
  }

  var normalized = mapper.createArrayNode();
  Set<String> seen = new HashSet<>();
  for (JsonNode d : rawDecisions) {
   if (!d.isObject()) throw new IllegalArgumentException("Each suggestion decision must be an object");
   String boxId = d.path("box_id").asText("").trim();
   if (boxId.isBlank() || !seen.add(boxId)) throw new IllegalArgumentException("Duplicate or blank decision box_id");
   String status = candidateStatus.get(boxId);
   if (status == null || "OK".equals(status)) throw new IllegalArgumentException("Decision references invalid or OK candidate: " + boxId);

   String decision = d.path("decision").asText("").trim();
   if (!SUPPORTED_DECISIONS.contains(decision)) throw new IllegalArgumentException("Invalid suggestion decision: " + decision);
   String source = d.path("source").asText("").trim();
   if (!SUPPORTED_DECISION_SOURCES.contains(source)) throw new IllegalArgumentException("Invalid decision source: " + source);

   JsonNode labelIdNode = d.get("label_id");
   String labelId = (labelIdNode != null && !labelIdNode.isNull()) ? labelIdNode.asText("").trim() : null;
   if (labelId != null && labelId.isBlank()) labelId = null;

   boolean allowNullLabel = "dismissed".equals(decision) || ("accepted".equals(decision) && "EXTRA".equals(status));
   if (labelId == null) {
    if (!allowNullLabel) throw new IllegalArgumentException("Decision requires non-null label_id for candidate: " + boxId);
   } else if (!labelIds.contains(labelId)) {
    throw new IllegalArgumentException("Decision label_id does not exist in corrected_labels: " + labelId);
   }

   var item = mapper.createObjectNode();
   item.put("box_id", boxId);
   if (labelId == null) item.putNull("label_id");
   else item.put("label_id", labelId);
   item.put("decision", decision);
   item.put("source", source);
   normalized.add(item);
  }
  return normalized.toString();
 }

 private static final int MAX_POLYGON_VERTICES = 512;

 private static double orient2d(double ax, double ay, double bx, double by, double cx, double cy) {
  return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
 }

 private static boolean onSegment(double ax, double ay, double bx, double by, double px, double py) {
  double eps = 1e-10;
  return px >= Math.min(ax, bx) - eps && px <= Math.max(ax, bx) + eps &&
   py >= Math.min(ay, by) - eps && py <= Math.max(ay, by) + eps;
 }

 private static boolean segmentsIntersect(double[] a1, double[] a2, double[] b1, double[] b2) {
  double eps = 1e-10;
  double o1 = orient2d(a1[0], a1[1], a2[0], a2[1], b1[0], b1[1]);
  double o2 = orient2d(a1[0], a1[1], a2[0], a2[1], b2[0], b2[1]);
  double o3 = orient2d(b1[0], b1[1], b2[0], b2[1], a1[0], a1[1]);
  double o4 = orient2d(b1[0], b1[1], b2[0], b2[1], a2[0], a2[1]);
  int s1 = Math.abs(o1) <= eps ? 0 : (o1 > 0 ? 1 : -1);
  int s2 = Math.abs(o2) <= eps ? 0 : (o2 > 0 ? 1 : -1);
  int s3 = Math.abs(o3) <= eps ? 0 : (o3 > 0 ? 1 : -1);
  int s4 = Math.abs(o4) <= eps ? 0 : (o4 > 0 ? 1 : -1);
  if (s1 * s2 < 0 && s3 * s4 < 0) return true;
  if (s1 == 0 && onSegment(a1[0], a1[1], a2[0], a2[1], b1[0], b1[1])) return true;
  if (s2 == 0 && onSegment(a1[0], a1[1], a2[0], a2[1], b2[0], b2[1])) return true;
  if (s3 == 0 && onSegment(b1[0], b1[1], b2[0], b2[1], a1[0], a1[1])) return true;
  if (s4 == 0 && onSegment(b1[0], b1[1], b2[0], b2[1], a2[0], a2[1])) return true;
  return false;
 }

 private static boolean coordsMatch(JsonNode a, JsonNode b) {
  if (a == null || b == null || !a.isArray() || !b.isArray() || a.size() != 4 || b.size() != 4) return false;
  for (int i = 0; i < 4; i++) {
   if (Math.abs(a.get(i).asDouble() - b.get(i).asDouble()) > 1e-7) return false;
  }
  return true;
 }

 /**
  * Validates optional Phase 5 label polygon geometry (finite [0,1], >=3 distinct non-self-intersecting
  * vertices, positive area, vertex cap, and bounding-box match within 1 original image pixel) while
  * preserving or guarding legacy polygon drops when omitted.
  */
 private com.fasterxml.jackson.databind.node.ArrayNode validateAndPrepareLabels(JsonNode correctedLabels, JsonNode image, ReviewResult existingResult) {
  Set<String> classes = Set.of("person", "rider", "bike", "motor", "car", "truck", "bus", "traffic light", "traffic sign", "bicycle", "motorcycle", "train");
  Map<String, JsonNode> existingById = new HashMap<>();
  if (existingResult != null && existingResult.correctedLabels != null) {
   JsonNode prev = parse(existingResult.correctedLabels);
   if (prev.isArray()) {
    for (JsonNode p : prev) {
     String pid = p.path("box_id").asText("");
     if (!pid.isBlank()) existingById.put(pid, p);
    }
   }
  }
  double imgW = Math.max(1.0, image.path("width").asDouble(1280.0));
  double imgH = Math.max(1.0, image.path("height").asDouble(720.0));
  double tolX = 1.0 / imgW + 1e-9;
  double tolY = 1.0 / imgH + 1e-9;

  var normalized = mapper.createArrayNode();
  Set<String> ids = new HashSet<>();
  for (JsonNode n : correctedLabels) {
   JsonNode c = n.path("coordinates");
   String boxId = n.path("box_id").asText();
   if (boxId.isBlank() || !ids.add(boxId) || !classes.contains(n.path("category").asText()) || !c.isArray() || c.size() != 4) {
    throw new IllegalArgumentException("Invalid bounding box");
   }
   for (JsonNode v : c) {
    if (!v.isNumber() || !Double.isFinite(v.asDouble()) || v.asDouble() < 0 || v.asDouble() > 1) {
     throw new IllegalArgumentException("Coordinates must be normalized");
    }
   }
   if (c.get(0).asDouble() >= c.get(2).asDouble() || c.get(1).asDouble() >= c.get(3).asDouble()) {
    throw new IllegalArgumentException("Invalid box area");
   }

   var copy = n.deepCopy();
   if (copy instanceof com.fasterxml.jackson.databind.node.ObjectNode obj) {
    JsonNode existingLabel = existingById.get(boxId);
    JsonNode existingPoly = (existingLabel != null && existingLabel.path("polygon").isArray()) ? existingLabel.get("polygon") : null;
    if (!obj.has("polygon")) {
     if (existingPoly != null) {
      if (coordsMatch(c, existingLabel.path("coordinates"))) {
       obj.set("polygon", existingPoly.deepCopy());
      } else {
       throw new ResponseStatusException(HttpStatus.CONFLICT, "Nhãn đã có đa giác bị đổi khung bởi client chưa hỗ trợ viền; vui lòng tải lại hoặc gửi thao tác bỏ viền rõ ràng.");
      }
     }
    } else if (obj.get("polygon").isNull()) {
     obj.remove("polygon");
    } else {
     JsonNode poly = obj.get("polygon");
     if (!poly.isArray() || poly.size() < 3 || poly.size() > MAX_POLYGON_VERTICES) {
      throw new IllegalArgumentException("Polygon must contain between 3 and " + MAX_POLYGON_VERTICES + " vertices");
     }
     int m = poly.size();
     double[][] pts = new double[m][2];
     double pMinX = 1.0, pMinY = 1.0, pMaxX = 0.0, pMaxY = 0.0;
     for (int i = 0; i < m; i++) {
      JsonNode pt = poly.get(i);
      if (!pt.isArray() || pt.size() != 2 || !pt.get(0).isNumber() || !pt.get(1).isNumber()) {
       throw new IllegalArgumentException("Polygon vertex must be [x, y]");
      }
      double x = pt.get(0).asDouble();
      double y = pt.get(1).asDouble();
      if (!Double.isFinite(x) || !Double.isFinite(y) || x < 0.0 || x > 1.0 || y < 0.0 || y > 1.0) {
       throw new IllegalArgumentException("Polygon coordinates must be normalized");
      }
      pts[i][0] = x;
      pts[i][1] = y;
      if (x < pMinX) pMinX = x;
      if (x > pMaxX) pMaxX = x;
      if (y < pMinY) pMinY = y;
      if (y > pMaxY) pMaxY = y;
     }
     if (Math.hypot(pts[0][0] - pts[m - 1][0], pts[0][1] - pts[m - 1][1]) <= 1e-8) {
      throw new IllegalArgumentException("Polygon must not repeat closing vertex");
     }
     double area2 = 0.0;
     for (int i = 0; i < m; i++) {
      double[] a = pts[i];
      double[] b = pts[(i + 1) % m];
      if (Math.hypot(a[0] - b[0], a[1] - b[1]) <= 1e-8) {
       throw new IllegalArgumentException("Polygon contains duplicate consecutive vertices");
      }
      area2 += a[0] * b[1] - b[0] * a[1];
     }
     if (Math.abs(area2) * 0.5 <= 1e-9) {
      throw new IllegalArgumentException("Polygon must have positive area");
     }
     for (int i = 0; i < m; i++) {
      double[] a1 = pts[i];
      double[] a2 = pts[(i + 1) % m];
      for (int j = i + 1; j < m; j++) {
       double[] b1 = pts[j];
       double[] b2 = pts[(j + 1) % m];
       boolean adj = j == (i + 1) % m || i == (j + 1) % m;
       if (adj) {
        boolean sharedNext = j == (i + 1) % m;
        double[] prev = sharedNext ? a1 : b1;
        double[] shared = sharedNext ? a2 : b2;
        double[] next = sharedNext ? b2 : a2;
        if (Math.abs(orient2d(prev[0], prev[1], shared[0], shared[1], next[0], next[1])) <= 1e-10) {
         double dot = (prev[0] - shared[0]) * (next[0] - shared[0]) + (prev[1] - shared[1]) * (next[1] - shared[1]);
         if (dot > 0) throw new IllegalArgumentException("Polygon edges cannot double back");
        }
        continue;
       }
       if (segmentsIntersect(a1, a2, b1, b2)) {
        throw new IllegalArgumentException("Polygon must not self-intersect");
       }
      }
     }
     if (Math.abs(c.get(0).asDouble() - pMinX) > tolX || Math.abs(c.get(2).asDouble() - pMaxX) > tolX ||
         Math.abs(c.get(1).asDouble() - pMinY) > tolY || Math.abs(c.get(3).asDouble() - pMaxY) > tolY) {
      throw new IllegalArgumentException("Box coordinates must match polygon bounds within 1 image pixel");
     }
    }
   }
   normalized.add(copy);
  }
  return normalized;
 }

 @Transactional public Map<String,Object> save(Long id,ResultRequest req){ReviewSession s=active(id);checkScope(s,req.imageId());JsonNode image=queue.image(req.imageId());if(!req.correctedLabels().isArray()||!req.confirmedErrors().isArray())throw new IllegalArgumentException("Labels and errors must be arrays");ReviewResult r=results.findBySessionIdAndImageId(id,req.imageId()).orElse(new ReviewResult());var normalizedLabels=validateAndPrepareLabels(req.correctedLabels(),image,r);Set<String> ids=new HashSet<>();for(JsonNode n:normalizedLabels)ids.add(n.path("box_id").asText());for(JsonNode e:req.confirmedErrors())if(!Set.of("MISSING","EXTRA","CLASS","LOOSE").contains(e.path("code").asText()))throw new IllegalArgumentException("Invalid confirmed error");String nextDecisions=validateSuggestionDecisions(s,image,req.suggestionDecisions(),ids,r.suggestionDecisions);r.sessionId=id;r.finalTaskId=req.reviewStatus()==ReviewStatus.SKIPPED?null:s.taskId;r.imageId=req.imageId();r.reviewMode=s.mode;r.reviewStatus=req.reviewStatus();r.imageRank=ordered(s).indexOf(image)+1;r.durationMs=req.durationMs();r.reviewedAt=Instant.now();r.originalLabels=queue.original(image,s.blind).toString();r.correctedLabels=normalizedLabels.toString();r.confirmedErrors=req.confirmedErrors().toString();r.suggestionDecisions=nextDecisions;results.save(r);log(id,r.imageId,r.reviewStatus.name(),r.durationMs,mapper.valueToTree(result(r)).toString());return result(r);}
 private JsonNode parse(String s){try{return mapper.readTree(s);}catch(Exception e){throw new IllegalStateException(e);}}
 private Map<String,Object> result(ReviewResult r){var out=new LinkedHashMap<String,Object>();out.put("image_id",r.imageId);out.put("review_status",r.reviewStatus.json());out.put("review_mode",r.reviewMode.json());out.put("image_rank",r.imageRank);out.put("duration_ms",r.durationMs);out.put("reviewed_at",r.reviewedAt);out.put("original_labels",parse(r.originalLabels));out.put("corrected_labels",parse(r.correctedLabels));out.put("confirmed_errors",parse(r.confirmedErrors));if(r.suggestionDecisions!=null)out.put("suggestion_decisions",parse(r.suggestionDecisions));return out;}
 public List<Map<String,Object>> results(Long id){get(id);return results.findBySessionIdOrderById(id).stream().map(this::result).toList();}
 public List<Map<String,Object>> logs(Long id){get(id);return logs.findBySessionIdOrderById(id).stream().map(l->Map.<String,Object>of("id",l.id,"image_id",Objects.toString(l.imageId,""),"action",l.action,"duration_ms",l.durationMs,"created_at",l.createdAt,"event_data",l.eventData)).toList();}
 @Transactional public void undo(Long id,String image){var s=active(id);checkScope(s,image);results.findBySessionIdAndImageId(id,image).ifPresent(r->{log(id,image,"UNDO_RESULT",0,mapper.valueToTree(result(r)).toString());results.delete(r);});}
}
